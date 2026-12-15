// computeum-ps2: headless ARMSX2 (PCSX2 fork) host for the Computeum desktop app.
// SPDX-License-Identifier: GPL-3.0+  (links ARMSX2/PCSX2, GPL-3.0+)
//
// Boots the VM from the command line, renders the GS offscreen (surfaceless Metal on macOS, no window), reads back
// the merged frame at native resolution every vsync and streams it, plus SPU2 audio and liveness, over NFB1 on
// fd 3 (docs/native-app-protocol.md). Pad input and commands come back on the same fd.
//
//   computeum-ps2 --bios <dir|file> --disc <iso|none|dump.gs> --nfb-fd 3 [--data <dir>]
//   computeum-ps2 --test-pattern --nfb-fd 3     (no BIOS: colour bars + 440 Hz tone, tests the transport)
//   computeum-ps2 --jit-probe                   (no BIOS: executes MAP_JIT code, tests W^X toggling)
//
// Host skeleton adapted from pcsx2-libretro/Main.cpp (Host:: callbacks, CPU-thread state machine).

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <functional>
#include <memory>
#include <mutex>
#include <optional>
#include <string>
#include <thread>
#include <vector>

#include "fmt/format.h"

#include "common/Assertions.h"
#include "common/Console.h"
#include "common/CrashHandler.h"
#include "common/Error.h"
#include "common/FileSystem.h"
#include "common/Path.h"
#include "common/ProgressCallback.h"
#include "common/SmallString.h"
#include "common/StringUtil.h"
#include "common/Threading.h"

#include "pcsx2/PrecompiledHeader.h"

#include "pcsx2/Achievements.h"
#include "pcsx2/CDVD/CDVDcommon.h"
#include "pcsx2/GS.h"
#include "pcsx2/GS/Renderers/Common/GSDevice.h"
#include "pcsx2/GS/Renderers/Common/GSRenderer.h"
#include "pcsx2/GS/Renderers/Common/GSTexture.h"
#include "pcsx2/GameList.h"
#include "pcsx2/Host.h"
#include "pcsx2/Host/AudioStream.h"
#include "pcsx2/INISettingsInterface.h"
#include "pcsx2/IopThread/OwnerAsserts.h"
#include "pcsx2/ImGui/FullscreenUI.h"
#include "pcsx2/ImGui/ImGuiFullscreen.h"
#include "pcsx2/ImGui/ImGuiManager.h"
#include "pcsx2/Input/InputManager.h"
#include "pcsx2/MTGS.h"
#include "pcsx2/PerformanceMetrics.h"
#include "pcsx2/SIO/Pad/Pad.h"
#include "pcsx2/SIO/Pad/PadBase.h"
#include "pcsx2/SIO/Pad/PadDualshock2.h"
#include "pcsx2/SPU2/spu2.h"
#include "pcsx2/VMManager.h"
#include "pcsx2/ps2/BiosTools.h"

#include "Nfb.h"
#include "Platform.h"

//////////////////////////////////////////////////////////////////////////
// State
//////////////////////////////////////////////////////////////////////////

namespace
{
	struct Options
	{
		std::string bios;
		std::string disc; // empty = no disc (BIOS browser)
		std::string data;
		int nfb_fd = -1;
		bool test_pattern = false;
		bool jit_probe = false;
		bool fast_boot = false; // --fast-boot: skip the BIOS intro (Sony logo, towers) and start the disc at once
	bool skip_bios_check = false; // test only: let VMManager report the missing BIOS itself
	};

	Options s_opts;

	std::unique_ptr<INISettingsInterface> s_base_settings;
	std::unique_ptr<INISettingsInterface> s_secrets_settings;

	std::atomic<bool> s_shutdown_requested{false};
	std::atomic<int> s_exit_code{0};

	std::mutex s_cpu_queue_lock;
	std::deque<std::function<void()>> s_cpu_queue;
	std::condition_variable s_cpu_queue_cv;
	std::atomic<std::thread::id> s_cpu_thread_id{};

	// Pad state from the host (reader thread writes, CPU thread applies).
	std::atomic<u32> s_pad_buttons[2] = {0, 0};
	std::atomic<u32> s_pad_analog[2] = {0x80808080u, 0x80808080u};
	std::atomic<bool> s_pad_dirty{false};

	// Frame readback (GS thread only).
	std::unique_ptr<GSDownloadTexture> s_download;
	std::atomic<u32> s_vsyncs{0};

	// Audio pull buffers (CPU thread only).
	std::vector<AudioStream::SampleType> s_audio_f;
	std::vector<s16> s_audio_s16;

	std::chrono::steady_clock::time_point s_start_time;
	std::chrono::steady_clock::time_point s_last_status;
} // namespace

static void HLog(const char* fmt_str) { std::fprintf(stderr, "[computeum-ps2] %s\n", fmt_str); }
template <typename... T>
static void LogF(fmt::format_string<T...> f, T&&... args)
{
	std::fprintf(stderr, "[computeum-ps2] %s\n", fmt::format(f, std::forward<T>(args)...).c_str());
}

static void RequestShutdown()
{
	s_shutdown_requested.store(true, std::memory_order_release);
	s_cpu_queue_cv.notify_all();
}

static void MaybeSendStatus()
{
	const auto now = std::chrono::steady_clock::now();
	if (now - s_last_status < std::chrono::seconds(1))
		return;
	s_last_status = now;
	// ticks = vsyncs seen by the GS so far; vclock = microseconds since launch (64-bit, lo/hi).
	const u64 us = static_cast<u64>(std::chrono::duration_cast<std::chrono::microseconds>(now - s_start_time).count());
	Nfb::SubmitStatus(s_vsyncs.load(std::memory_order_relaxed), us);
}

//////////////////////////////////////////////////////////////////////////
// Input
//////////////////////////////////////////////////////////////////////////

static void OnRecord(const Nfb::Record& r)
{
	if (r.kind == Nfb::IN_PAD)
	{
		if (r.a > 1)
			return;
		s_pad_buttons[r.a].store(r.b & 0xFFFFu, std::memory_order_relaxed);
		s_pad_analog[r.a].store(r.c, std::memory_order_relaxed);
		s_pad_dirty.store(true, std::memory_order_release);
	}
	else if (r.kind == Nfb::IN_COMMAND)
	{
		if (r.a == 1)
		{
			HLog("command: reset");
			Host::RunOnCPUThread([] {
				if (VMManager::HasValidVM())
					VMManager::SetState(VMState::Resetting);
			});
		}
		else if (r.a == 2)
			HLog("command: eject/open tray (not implemented in v1, ignored)");
		else
			LogF("command {} ignored", r.a);
	}
}

// Bit order of the protocol mask == DualShock 2 wire order == PadDualshock2::Inputs 0..15.
static void ApplyPads()
{
	if (!s_pad_dirty.exchange(false, std::memory_order_acquire) || !VMManager::HasValidVM())
		return;
	static constexpr u32 kButtons[16] = {
		PadDualshock2::Inputs::PAD_SELECT, PadDualshock2::Inputs::PAD_L3, PadDualshock2::Inputs::PAD_R3,
		PadDualshock2::Inputs::PAD_START, PadDualshock2::Inputs::PAD_UP, PadDualshock2::Inputs::PAD_RIGHT,
		PadDualshock2::Inputs::PAD_DOWN, PadDualshock2::Inputs::PAD_LEFT, PadDualshock2::Inputs::PAD_L2,
		PadDualshock2::Inputs::PAD_R2, PadDualshock2::Inputs::PAD_L1, PadDualshock2::Inputs::PAD_R1,
		PadDualshock2::Inputs::PAD_TRIANGLE, PadDualshock2::Inputs::PAD_CIRCLE, PadDualshock2::Inputs::PAD_CROSS,
		PadDualshock2::Inputs::PAD_SQUARE};
	for (u32 port = 0; port < 2; port++)
	{
		PadBase* pad = Pad::GetPad(static_cast<u8>(port));
		if (!pad || pad->GetType() != Pad::ControllerType::DualShock2)
			continue;
		const u32 b = s_pad_buttons[port].load(std::memory_order_relaxed);
		for (u32 i = 0; i < 16; i++)
			pad->Set(kButtons[i], (b >> i) & 1 ? 1.0f : 0.0f);
		const u32 c = s_pad_analog[port].load(std::memory_order_relaxed);
		const auto split = [&](u8 v, u32 neg, u32 pos) {
			const float f = (static_cast<float>(v) - 128.0f) / 127.0f;
			pad->Set(pos, std::clamp(f, 0.0f, 1.0f));
			pad->Set(neg, std::clamp(-f, 0.0f, 1.0f));
		};
		split(u8(c), PadDualshock2::Inputs::PAD_L_LEFT, PadDualshock2::Inputs::PAD_L_RIGHT);
		split(u8(c >> 8), PadDualshock2::Inputs::PAD_L_UP, PadDualshock2::Inputs::PAD_L_DOWN);
		split(u8(c >> 16), PadDualshock2::Inputs::PAD_R_LEFT, PadDualshock2::Inputs::PAD_R_RIGHT);
		split(u8(c >> 24), PadDualshock2::Inputs::PAD_R_UP, PadDualshock2::Inputs::PAD_R_DOWN);
	}
}

//////////////////////////////////////////////////////////////////////////
// Audio: SPU2 mixes into the Null backend's ring; we drain it once per vsync on the CPU thread
// (same thread that may recreate the stream, so no use-after-free), convert to s16 and queue AUDIO.
//////////////////////////////////////////////////////////////////////////

static void PumpAudio()
{
	AudioStream* stream = SPU2::GetOutputStream();
	if (!stream)
		return;
	constexpr u32 kChunk = 960; // <= 20 ms at 48 kHz
	s_audio_f.resize(kChunk * 2);
	s_audio_s16.resize(kChunk * 2);
	u32 frames;
	while ((frames = stream->PullFrames(s_audio_f.data(), kChunk)) > 0)
	{
		for (u32 i = 0; i < frames * 2; i++)
			s_audio_s16[i] = static_cast<s16>(std::clamp(s_audio_f[i], -1.0f, 1.0f) * 32767.0f);
		Nfb::SubmitAudio(stream->GetSampleRate(), s_audio_s16.data(), frames);
	}
}

//////////////////////////////////////////////////////////////////////////
// Frame readback. Host::BeginPresentFrame() is called by GSRenderer::VSync on the GS thread after the frame
// is merged and right before presentation (surfaceless => the device skips the present itself). At that
// point g_gs_device->GetCurrent() is the merged display frame at internal resolution (native, upscale 1x).
//////////////////////////////////////////////////////////////////////////

static void ReadbackCurrentFrame()
{
	s_vsyncs.fetch_add(1, std::memory_order_relaxed);
	if (!g_gs_device)
		return;
	GSTexture* cur = g_gs_device->GetCurrent();
	if (!cur)
		return;
	const u32 w = static_cast<u32>(cur->GetWidth());
	const u32 h = static_cast<u32>(cur->GetHeight());
	if (cur->GetFormat() != GSTexture::Format::Color)
	{
		// Unusual target format: let the renderer convert (slower; allocates per call).
		u32 sw = 0, sh = 0;
		std::vector<u32> px;
		if (g_gs_renderer && g_gs_renderer->SaveSnapshotToMemory(0, 0, false, true, &sw, &sh, &px))
			Nfb::SubmitFrame(sw, sh, reinterpret_cast<const u8*>(px.data()), sw * 4, true);
		return;
	}
	if (!s_download || s_download->GetWidth() != w || s_download->GetHeight() != h)
	{
		s_download.reset();
		s_download = g_gs_device->CreateDownloadTexture(w, h, GSTexture::Format::Color);
		if (!s_download)
			return;
		LogF("frame size {}x{}", w, h);
	}
	const GSVector4i rc(0, 0, static_cast<int>(w), static_cast<int>(h));
	s_download->CopyFromTexture(rc, cur, rc, 0);
	s_download->Flush(); // v1: synchronous GPU wait each vsync; double-buffer later
	if (s_download->Map(rc))
	{
		Nfb::SubmitFrame(w, h, s_download->GetMapPointer(), s_download->GetMapPitch(), true);
		s_download->Unmap();
	}
}

//////////////////////////////////////////////////////////////////////////
// Config
//////////////////////////////////////////////////////////////////////////

static std::string FindBiosInDir(const std::string& dir, std::string* desc)
{
	FileSystem::FindResultsArray files;
	FileSystem::FindFiles(dir.c_str(), "*", FILESYSTEM_FIND_FILES | FILESYSTEM_FIND_SORT_BY_NAME, &files);
	for (const auto& fd : files)
	{
		if (fd.Size < 4 * 1024 * 1024 || fd.Size > 8 * 1024 * 1024)
			continue;
		u32 version, region;
		std::string description, zone;
		if (IsConsoleBIOS(fd.FileName.c_str(), version, description, region, zone))
		{
			*desc = description;
			return fd.FileName;
		}
	}
	return {};
}

// Resolves --bios to (folder, filename). Returns false with a message if no usable BIOS.
static bool ResolveBios(std::string* folder, std::string* file, std::string* err)
{
	if (s_opts.bios.empty())
	{
		*err = "no BIOS given (--bios <dir or file>). A PS2 BIOS dump is required and is not included.";
		return false;
	}
	const std::string path = Path::Canonicalize(Path::RealPath(s_opts.bios));
	std::string desc;
	if (FileSystem::DirectoryExists(path.c_str()))
	{
		const std::string found = FindBiosInDir(path, &desc);
		if (found.empty())
		{
			*err = fmt::format("no PS2 BIOS image found in '{}' (expected a 4 MB console BIOS dump, e.g. SCPH-*.bin).", path);
			return false;
		}
		*folder = path;
		*file = std::string(Path::GetFileName(found));
	}
	else if (FileSystem::FileExists(path.c_str()))
	{
		u32 version, region;
		std::string zone;
		if (!IsConsoleBIOS(path.c_str(), version, desc, region, zone))
		{
			*err = fmt::format("'{}' is not a PS2 console BIOS image.", path);
			return false;
		}
		*folder = std::string(Path::GetDirectory(path));
		*file = std::string(Path::GetFileName(path));
	}
	else
	{
		*err = fmt::format("BIOS path '{}' does not exist.", path);
		return false;
	}
	LogF("BIOS: {} ({})", Path::Combine(*folder, *file), desc);
	return true;
}

static bool InitializeConfig(const std::string& bios_folder, const std::string& bios_file)
{
	EmuFolders::SetAppRoot();
	// Resources: <exe dir>/resources (symlinked/copied at build time).
	EmuFolders::Resources = Path::Combine(EmuFolders::AppRoot, "resources");
	if (!FileSystem::DirectoryExists(EmuFolders::Resources.c_str()) && !EmuFolders::SetResourcesDirectory())
	{
		LogF("resources directory missing: {}", EmuFolders::Resources);
		return false;
	}

	std::string data = s_opts.data;
	if (data.empty())
	{
		const char* home = std::getenv("HOME");
		data = home ? Path::Combine(home, ".computeum/ps2") : Path::Combine(EmuFolders::AppRoot, "ps2-data");
	}
	FileSystem::EnsureDirectoryExists(data.c_str(), true);
	EmuFolders::DataRoot = Path::Canonicalize(Path::RealPath(data));
	EmuFolders::Settings = Path::Combine(EmuFolders::DataRoot, "inis");
	FileSystem::EnsureDirectoryExists(EmuFolders::Settings.c_str(), false);
	CrashHandler::SetWriteDirectory(EmuFolders::DataRoot);
	LogF("data: {}", EmuFolders::DataRoot);

	const char* hw_err = nullptr;
	if (!VMManager::PerformEarlyHardwareChecks(&hw_err))
	{
		LogF("hardware check failed: {}", hw_err ? hw_err : "unknown");
		return false;
	}

	{
		const std::string roboto =
			EmuFolders::GetOverridableResourcePath("fonts" FS_OSPATH_SEPARATOR_STR "Roboto-Regular.ttf");
		const auto font = FileSystem::MapBinaryFileForRead(roboto.c_str());
		if (!font.empty())
		{
			std::vector<ImGuiManager::FontInfo> fonts;
			ImGuiManager::FontInfo fi{};
			fi.data = font;
			fonts.push_back(fi);
			ImGuiManager::SetFonts(std::move(fonts));
		}
	}

	const std::string ini_path = Path::Combine(EmuFolders::Settings, "computeum-ps2.ini");
	const bool ini_exists = FileSystem::FileExists(ini_path.c_str());
	s_base_settings = std::make_unique<INISettingsInterface>(ini_path);
	Host::Internal::SetBaseSettingsLayer(s_base_settings.get());
	if (!ini_exists || !s_base_settings->Load() || !VMManager::Internal::CheckSettingsVersion())
		VMManager::SetDefaultSettings(*s_base_settings, true, true, true, true, true);

	const std::string secrets_path = Path::Combine(EmuFolders::Settings, "secrets.ini");
	s_secrets_settings = std::make_unique<INISettingsInterface>(secrets_path);
	Host::Internal::SetSecretsSettingsLayer(s_secrets_settings.get());

	{
		auto lock = Host::GetSettingsLock();
		SettingsInterface& si = *s_base_settings;
#ifdef __APPLE__
		si.SetIntValue("EmuCore/GS", "Renderer", static_cast<int>(GSRendererType::Metal));
#else
		si.SetIntValue("EmuCore/GS", "Renderer", static_cast<int>(GSRendererType::VK));
#endif
		si.SetFloatValue("EmuCore/GS", "upscale_multiplier", 1.0f); // native internal resolution
		si.SetBoolValue("EmuCore/GS", "OsdShowMessages", false);
		si.SetBoolValue("EmuCore/GS", "FrameLimitEnable", true); // no swapchain: the limiter is the pacing
		si.SetIntValue("EmuCore/GS", "VsyncEnable", 0);
		si.SetStringValue("SPU2/Output", "Backend", "Null"); // we drain the ring ourselves (PumpAudio)
		si.SetBoolValue("InputSources", "SDL", false);
		si.SetBoolValue("InputSources", "Keyboard", false);
		si.SetBoolValue("UI", "StartBigPictureMode", false);
		si.SetBoolValue("EmuCore", "EnableFastBoot", s_opts.fast_boot);
		if (!bios_folder.empty())
			si.SetStringValue("Folders", "Bios", bios_folder.c_str());
		si.SetStringValue("Filenames", "BIOS", bios_file.c_str());
		for (u32 i = 0; i < 2; i++)
			si.SetStringValue(Pad::GetConfigSection(i).c_str(), "Type", "DualShock2");
	}

	Error save_error;
	if (!s_base_settings->Save(&save_error))
		LogF("failed to save config: {}", save_error.GetDescription());

	VMManager::Internal::LoadStartupSettings();
	return true;
}

//////////////////////////////////////////////////////////////////////////
// Host:: callbacks (headless)
//////////////////////////////////////////////////////////////////////////

void Host::CommitBaseSettingChanges()
{
	if (!s_base_settings)
		return;
	Error err;
	if (!s_base_settings->Save(&err))
		Console.ErrorFmt("Failed to save settings: {}", err.GetDescription());
}

void Host::LoadSettings(SettingsInterface& si, std::unique_lock<std::mutex>& lock) {}
void Host::CheckForSettingsChanges(const Pcsx2Config& old_config) {}
bool Host::RequestResetSettings(bool folders, bool core, bool controllers, bool hotkeys, bool ui) { return false; }
void Host::SetDefaultUISettings(SettingsInterface& si) { si.SetBoolValue("UI", "StartBigPictureMode", false); }
bool Host::LocaleCircleConfirm() { return false; }

std::unique_ptr<ProgressCallback> Host::CreateHostProgressCallback()
{
	return ProgressCallback::CreateNullProgressCallback();
}

void Host::ReportInfoAsync(const std::string_view title, const std::string_view message)
{
	if (!message.empty())
		LogF("{}{}{}", title, title.empty() ? "" : ": ", message);
}

void Host::ReportErrorAsync(const std::string_view title, const std::string_view message)
{
	if (!message.empty())
		LogF("ERROR {}{}{}", title, title.empty() ? "" : ": ", message);
}

void Host::OpenURL(const std::string_view url) {}
bool Host::CopyTextToClipboard(const std::string_view text) { return false; }
std::string Host::GetTextFromClipboard() { return std::string(); }
void Host::BeginTextInput() {}
void Host::EndTextInput() {}

static std::optional<WindowInfo> HeadlessWindowInfo()
{
	WindowInfo wi;
	wi.type = WindowInfo::Type::Surfaceless;
	wi.surface_width = 640;
	wi.surface_height = 448;
	wi.surface_scale = 1.0f;
	return wi;
}

std::optional<WindowInfo> Host::GetTopLevelWindowInfo() { return HeadlessWindowInfo(); }
void Host::OnInputDeviceConnected(const std::string_view identifier, const std::string_view device_name) {}
void Host::OnInputDeviceDisconnected(const InputBindingKey key, const std::string_view identifier) {}
void Host::SetMouseMode(bool relative_mode, bool hide_cursor) {}
void Host::SetMouseLock(bool state) {}
std::optional<WindowInfo> Host::AcquireRenderWindow(bool recreate_window) { return HeadlessWindowInfo(); }

void Host::ReleaseRenderWindow()
{
	s_download.reset(); // GS device is going away
}

void Host::BeginPresentFrame()
{
	ReadbackCurrentFrame();
}

void Host::RequestResizeHostDisplay(s32 width, s32 height) {}
void Host::OnVMStarting() { HLog("VM starting"); }
void Host::OnVMStarted() { HLog("VM started"); }
void Host::OnVMDestroyed() { HLog("VM destroyed"); }
void Host::OnVMPaused() {}
void Host::OnVMResumed() {}

void Host::OnGameChanged(const std::string& title, const std::string& elf_override, const std::string& disc_path,
	const std::string& disc_serial, u32 disc_crc, u32 current_crc)
{
	if (!title.empty())
		LogF("game: {} (serial {}, CRC {:08X})", title, disc_serial, current_crc);
}

void Host::OnPerformanceMetricsUpdated() {}
void Host::OnSaveStateLoading(const std::string_view filename) {}
void Host::OnSaveStateLoaded(const std::string_view filename, bool was_successful) {}
void Host::OnSaveStateSaved(const std::string_view filename) {}

static void DrainCPUThreadQueue()
{
	for (;;)
	{
		std::function<void()> fn;
		{
			std::lock_guard<std::mutex> lock(s_cpu_queue_lock);
			if (s_cpu_queue.empty())
				return;
			fn = std::move(s_cpu_queue.front());
			s_cpu_queue.pop_front();
		}
		fn();
	}
}

// Called by the core on the CPU thread every vsync.
void Host::PumpMessagesOnCPUThread()
{
	if (s_shutdown_requested.load(std::memory_order_acquire) && VMManager::HasValidVM())
		VMManager::SetState(VMState::Stopping);
	DrainCPUThreadQueue();
	ApplyPads();
	PumpAudio();
	MaybeSendStatus();
}

void Host::RunOnCPUThread(std::function<void()> function, bool block)
{
	BLOCKING_HOST_CALL_ASSERT(block);
	if (block)
	{
		if (s_cpu_thread_id.load(std::memory_order_acquire) == std::this_thread::get_id())
		{
			function();
			return;
		}
		std::mutex done_lock;
		std::condition_variable done_cv;
		bool done = false;
		auto wrapped = [&function, &done_lock, &done_cv, &done]() {
			function();
			std::lock_guard<std::mutex> lk(done_lock);
			done = true;
			done_cv.notify_all();
		};
		{
			std::lock_guard<std::mutex> lock(s_cpu_queue_lock);
			s_cpu_queue.emplace_back(std::move(wrapped));
		}
		s_cpu_queue_cv.notify_all();
		std::unique_lock<std::mutex> lk(done_lock);
		done_cv.wait(lk, [&done]() { return done; });
		return;
	}
	{
		std::lock_guard<std::mutex> lock(s_cpu_queue_lock);
		s_cpu_queue.emplace_back(std::move(function));
	}
	s_cpu_queue_cv.notify_all();
}

void Host::RunOnGSThread(std::function<void()> function)
{
	RunOnCPUThread([fn = std::move(function)]() {
		if (MTGS::IsOpen())
			MTGS::RunOnGSThread(std::move(fn));
	});
}

void Host::RefreshGameListAsync(bool invalidate_cache) {}
void Host::CancelGameListRefresh() {}
bool Host::IsFullscreen() { return true; }
void Host::SetFullscreen(bool enabled) {}

void Host::RequestExitApplication(bool allow_confirm)
{
	RequestShutdown();
	if (VMManager::HasValidVM())
		VMManager::SetState(VMState::Stopping);
}

void Host::RequestExitBigPicture() {}
void Host::RequestVMShutdown(bool allow_confirm, bool allow_save_state, bool default_save_state)
{
	VMManager::SetState(VMState::Stopping);
}

void Host::OnAchievementsLoginSuccess(const char* username, u32 points, u32 sc_points, u32 unread_messages) {}
void Host::OnAchievementsLoginRequested(Achievements::LoginRequestReason reason) {}
void Host::OnAchievementsHardcoreModeChanged(bool enabled) {}
bool Host::HasNativeAchievementNotifications() { return false; }
void Host::OnAchievementNotification(const char*, float, const char*, const char*, const char*) {}
void Host::OnAchievementsRefreshed() {}
void Host::OnCoverDownloaderOpenRequested() {}
void Host::OnCreateMemoryCardOpenRequested() {}
bool Host::InBatchMode() { return true; }
bool Host::InNoGUIMode() { return true; }
bool Host::ShouldPreferHostFileSelector() { return false; }

void Host::OpenHostFileSelectorAsync(std::string_view title, bool select_directory, FileSelectorCallback callback,
	FileSelectorFilters filters, std::string_view initial_directory)
{
	callback(std::string());
}

int Host::LocaleSensitiveCompare(std::string_view lhs, std::string_view rhs)
{
	const int res = std::strncmp(lhs.data(), rhs.data(), std::min(lhs.size(), rhs.size()));
	if (res != 0)
		return res;
	return lhs.size() > rhs.size() ? 1 : (lhs.size() < rhs.size() ? -1 : 0);
}

s32 Host::Internal::GetTranslatedStringImpl(
	const std::string_view context, const std::string_view msg, char* tbuf, size_t tbuf_space)
{
	if (msg.size() > tbuf_space)
		return -1;
	if (msg.empty())
		return 0;
	std::memcpy(tbuf, msg.data(), msg.size());
	return static_cast<s32>(msg.size());
}

std::string Host::TranslatePluralToString(const char* context, const char* msg, const char* disambiguation, int count)
{
	TinyString count_str = TinyString::from_format("{}", count);
	std::string ret(msg);
	for (;;)
	{
		std::string::size_type pos = ret.find("%n");
		if (pos == std::string::npos)
			break;
		ret.replace(pos, 2, count_str.view());
	}
	return ret;
}

std::optional<u32> InputManager::ConvertHostKeyboardStringToCode(const std::string_view str) { return std::nullopt; }
std::optional<std::string> InputManager::ConvertHostKeyboardCodeToString(u32 code) { return std::nullopt; }
const char* InputManager::ConvertHostKeyboardCodeToIcon(u32 code) { return nullptr; }

BEGIN_HOTKEY_LIST(g_host_hotkeys)
END_HOTKEY_LIST()

//////////////////////////////////////////////////////////////////////////
// CPU thread
//////////////////////////////////////////////////////////////////////////

static void CPUThreadMain(VMBootParameters params)
{
	Threading::SetNameOfCurrentThread("CPU Thread");
	s_cpu_thread_id.store(std::this_thread::get_id(), std::memory_order_release);

	if (!VMManager::Internal::CPUThreadInitialize())
	{
		HLog("CPU thread init failed");
		VMManager::Internal::CPUThreadShutdown();
		s_exit_code.store(4);
		Platform::QuitMainLoop();
		return;
	}
	VMManager::ApplySettings();

	std::optional<VMBootParameters> pending = std::move(params);
	while (!s_shutdown_requested.load(std::memory_order_acquire))
	{
		DrainCPUThreadQueue();
		const VMState state = VMManager::GetState();
		switch (state)
		{
			case VMState::Initializing:
				continue;
			case VMState::Running:
				VMManager::Execute();
				continue;
			case VMState::Resetting:
				VMManager::Reset();
				continue;
			case VMState::Stopping:
				VMManager::Shutdown(false);
				continue;
			case VMState::Paused:
			case VMState::Shutdown:
			{
				if (pending.has_value())
				{
					VMBootParameters bp = std::move(*pending);
					pending.reset();
					Error err;
					const VMBootResult br = VMManager::Initialize(bp, &err);
					if (br != VMBootResult::StartupSuccess)
					{
						LogF("ERROR: boot failed (result {}): {}", static_cast<int>(br), err.GetDescription());
						s_exit_code.store(5);
						RequestShutdown();
						break;
					}
					VMManager::SetState(VMState::Running);
					continue;
				}
				if (state == VMState::Shutdown)
				{
					RequestShutdown();
					break;
				}
				std::unique_lock<std::mutex> lock(s_cpu_queue_lock);
				s_cpu_queue_cv.wait_for(lock, std::chrono::milliseconds(16), [] { return !s_cpu_queue.empty(); });
				continue;
			}
			default:
				continue;
		}
	}

	if (VMManager::HasValidVM())
		VMManager::Shutdown(false);
	if (MTGS::IsOpen())
	{
		MTGS::SetRunIdle(false);
		MTGS::WaitForClose();
	}
	VMManager::Internal::CPUThreadShutdown();
	s_cpu_thread_id.store(std::thread::id{}, std::memory_order_release);
	Platform::QuitMainLoop();
}

//////////////////////////////////////////////////////////////////////////
// Test pattern (no BIOS): colour bars with a moving bar + 440 Hz tone, at ~60 Hz, until EOF.
//////////////////////////////////////////////////////////////////////////

static int RunTestPattern()
{
	const u32 sizes[2][2] = {{640, 448}, {512, 448}};
	std::vector<u32> px;
	std::vector<s16> pcm(800 * 2);
	double phase = 0.0;
	u32 n = 0;
	auto next = std::chrono::steady_clock::now();
	while (!s_shutdown_requested.load())
	{
		const u32 w = sizes[(n / 120) & 1][0], h = sizes[(n / 120) & 1][1]; // size change every 2 s
		px.resize(size_t(w) * h);
		static const u32 bars[8] = {0xFFFFFFFF, 0xFF00FFFF, 0xFFFFFF00, 0xFF00FF00, 0xFFFF00FF, 0xFF0000FF,
			0xFFFF0000, 0xFF000000}; // ABGR in memory = RGBA bytes
		for (u32 y = 0; y < h; y++)
			for (u32 x = 0; x < w; x++)
				px[size_t(y) * w + x] = ((x + n * 4) % w) < 8 ? 0xFF808080 : bars[(x * 8) / w];
		Nfb::SubmitFrame(w, h, reinterpret_cast<const u8*>(px.data()), w * 4, false);
		for (u32 i = 0; i < 800; i++) // 800 frames = 16.7 ms at 48 kHz
		{
			const s16 v = static_cast<s16>(std::sin(phase) * 8000.0);
			phase += 2.0 * 3.14159265358979 * 440.0 / 48000.0;
			pcm[i * 2] = pcm[i * 2 + 1] = v;
		}
		Nfb::SubmitAudio(48000, pcm.data(), 800);
		s_vsyncs.fetch_add(1);
		MaybeSendStatus();
		n++;
		next += std::chrono::microseconds(16667);
		std::this_thread::sleep_until(next);
	}
	return 0;
}

//////////////////////////////////////////////////////////////////////////
// main
//////////////////////////////////////////////////////////////////////////

static void Usage()
{
	std::fprintf(stderr,
		"usage: computeum-ps2 --bios <dir|file> --disc <iso|none> --nfb-fd <fd> [--data <dir>] [--fast-boot]\n"
		"       computeum-ps2 --test-pattern --nfb-fd <fd>\n"
		"       computeum-ps2 --jit-probe\n"
		"env COMPUTEUM_NFB_FD=<fd> works in place of --nfb-fd.\n");
}

static bool ParseArgs(int argc, char* argv[])
{
	if (const char* e = std::getenv("COMPUTEUM_NFB_FD"))
		s_opts.nfb_fd = std::atoi(e);
	for (int i = 1; i < argc; i++)
	{
		const std::string a = argv[i];
		const bool has_val = i + 1 < argc;
		if (a == "--bios" && has_val)
			s_opts.bios = argv[++i];
		else if (a == "--disc" && has_val)
		{
			s_opts.disc = argv[++i];
			if (s_opts.disc == "none")
				s_opts.disc.clear();
		}
		else if (a == "--data" && has_val)
			s_opts.data = argv[++i];
		else if (a == "--nfb-fd" && has_val)
			s_opts.nfb_fd = std::atoi(argv[++i]);
		else if (a == "--fast-boot")
			s_opts.fast_boot = true;
		else if (a == "--test-pattern")
			s_opts.test_pattern = true;
		else if (a == "--jit-probe")
			s_opts.jit_probe = true;
		else if (a == "--skip-bios-check")
			s_opts.skip_bios_check = true;
		else if (a == "-h" || a == "--help")
			return false;
		else
		{
			std::fprintf(stderr, "[computeum-ps2] unknown argument '%s'\n", a.c_str());
			return false;
		}
	}
	return true;
}

int main(int argc, char* argv[])
{
	std::signal(SIGPIPE, SIG_IGN);
	s_start_time = std::chrono::steady_clock::now();
	s_last_status = s_start_time - std::chrono::seconds(2);

	if (!ParseArgs(argc, argv))
	{
		Usage();
		return 2;
	}
	if (s_opts.jit_probe)
		return Platform::JitProbe();

	if (s_opts.nfb_fd < 0)
	{
		HLog("ERROR: no NFB fd (--nfb-fd or COMPUTEUM_NFB_FD)");
		Usage();
		return 2;
	}
	if (!Nfb::Start(s_opts.nfb_fd, OnRecord, [] {
			HLog("host closed the pipe; shutting down");
			RequestShutdown();
			Host::RunOnCPUThread([] {
				if (VMManager::HasValidVM())
					VMManager::SetState(VMState::Stopping);
			});
		}))
		return 2;

	// Core log to stderr (the app collects stderr). COMPUTEUM_PS2_LOG=debug for more.
	{
		const char* lvl = std::getenv("COMPUTEUM_PS2_LOG");
		Log::SetConsoleOutputLevel((lvl && std::strcmp(lvl, "debug") == 0) ? LOGLEVEL_DEBUG : LOGLEVEL_INFO);
	}

	int rc = 0;
	if (s_opts.test_pattern)
	{
		rc = RunTestPattern();
		Nfb::Stop();
		return rc;
	}

	// GS dumps (.gs/.gs.xz/.gs.zst) replay without a BIOS.
	const bool is_dump = StringUtil::EndsWithNoCase(s_opts.disc, ".gs") || StringUtil::EndsWithNoCase(s_opts.disc, ".gs.xz") ||
						 StringUtil::EndsWithNoCase(s_opts.disc, ".gs.zst");
	std::string bios_folder, bios_file, err;
	if (is_dump || s_opts.skip_bios_check)
	{
		bios_folder = s_opts.bios.empty() ? std::string() : Path::Canonicalize(Path::RealPath(s_opts.bios));
	}
	else if (!ResolveBios(&bios_folder, &bios_file, &err))
	{
		LogF("ERROR: {}", err);
		Nfb::Stop();
		return 3;
	}

	if (!InitializeConfig(bios_folder, bios_file))
	{
		Nfb::Stop();
		return 4;
	}

	VMBootParameters params;
	if (s_opts.disc.empty())
		params.source_type = CDVD_SourceType::NoDisc; // BIOS browser
	else
	{
		if (!FileSystem::FileExists(s_opts.disc.c_str()))
		{
			LogF("ERROR: disc image '{}' not found", s_opts.disc);
			Nfb::Stop();
			return 3;
		}
		params.filename = s_opts.disc;
	}
	// A real console plays the BIOS intro before the disc; --fast-boot skips it.
	params.fast_boot = s_opts.fast_boot && !s_opts.disc.empty();

	std::thread cpu(CPUThreadMain, std::move(params));
	Platform::RunMainLoop(); // macOS: services dispatch_sync(main) from the GS device
	cpu.join();
	Nfb::Stop();
	rc = s_exit_code.load();
	LogF("exit {}", rc);
	return rc;
}
