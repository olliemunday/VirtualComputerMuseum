// macOS: main-thread run loop + JIT probe (MAP_JIT / pthread_jit_write_protect_np).
#include "Platform.h"

#include <CoreFoundation/CoreFoundation.h>
#include <atomic>
#include <cerrno>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <libkern/OSCacheControl.h>
#include <pthread.h>
#include <sys/mman.h>

static std::atomic<CFRunLoopRef> s_main_loop{nullptr};
static std::atomic<bool> s_quit{false};

void Platform::RunMainLoop()
{
	s_main_loop.store(CFRunLoopGetCurrent());
	// Wake up periodically too, so a quit that races the store above is still seen.
	while (!s_quit.load())
		CFRunLoopRunInMode(kCFRunLoopDefaultMode, 0.25, false);
}

void Platform::QuitMainLoop()
{
	s_quit.store(true);
	if (CFRunLoopRef rl = s_main_loop.load())
	{
		CFRunLoopStop(rl);
		CFRunLoopWakeUp(rl);
	}
}

int Platform::JitProbe()
{
#if defined(__aarch64__)
	const size_t size = 16384;
	void* p = mmap(nullptr, size, PROT_READ | PROT_WRITE | PROT_EXEC, MAP_PRIVATE | MAP_ANON | MAP_JIT, -1, 0);
	if (p == MAP_FAILED)
	{
		std::fprintf(stderr, "[jit-probe] mmap(MAP_JIT, RWX) failed: %s\n", std::strerror(errno));
		return 1;
	}
	pthread_jit_write_protect_np(0);
	static const uint32_t code[] = {0x52800540u /* mov w0,#42 */, 0xD65F03C0u /* ret */};
	std::memcpy(p, code, sizeof(code));
	pthread_jit_write_protect_np(1);
	sys_icache_invalidate(p, sizeof(code));
	const int r = reinterpret_cast<int (*)()>(p)();
	munmap(p, size);
	std::fprintf(stderr, "[jit-probe] MAP_JIT + pthread_jit_write_protect_np: generated code returned %d (%s)\n", r,
		r == 42 ? "OK" : "WRONG");
	return r == 42 ? 0 : 1;
#else
	const size_t size = 16384;
	void* p = mmap(nullptr, size, PROT_READ | PROT_WRITE | PROT_EXEC, MAP_PRIVATE | MAP_ANON, -1, 0);
	if (p == MAP_FAILED)
	{
		std::fprintf(stderr, "[jit-probe] mmap(RWX) failed: %s\n", std::strerror(errno));
		return 1;
	}
	static const unsigned char code[] = {0xB8, 42, 0, 0, 0, 0xC3}; // mov eax,42; ret
	std::memcpy(p, code, sizeof(code));
	const int r = reinterpret_cast<int (*)()>(p)();
	munmap(p, size);
	std::fprintf(stderr, "[jit-probe] RWX code returned %d (%s)\n", r, r == 42 ? "OK" : "WRONG");
	return r == 42 ? 0 : 1;
#endif
}
