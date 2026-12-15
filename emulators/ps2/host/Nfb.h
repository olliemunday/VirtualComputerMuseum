// NFB1 transport (docs/native-app-protocol.md): emulator -> host messages, host -> emulator 16-byte records,
// over one full-duplex byte stream (fd 3 socketpair on macOS/Linux). POSIX only for now; a Windows named-pipe
// version would replace Nfb.cpp and keep this interface.
#pragma once

#include <cstdint>
#include <functional>
#include <vector>

namespace Nfb
{
	enum : uint32_t
	{
		MAGIC = 0x3142464Eu, // "NFB1"
		MSG_FRAME = 1,
		MSG_STATUS = 2,
		MSG_AUDIO = 3,

		IN_PAD = 3,
		IN_COMMAND = 4,
	};

	struct Record
	{
		uint32_t kind, a, b, c;
	};

	/// Starts the writer and reader threads. on_record runs on the reader thread; on_eof once when the peer
	/// closes (or the fd fails).
	bool Start(int fd, std::function<void(const Record&)> on_record, std::function<void()> on_eof);
	/// Flushes queued messages (bounded wait), stops the threads. Does not close the fd.
	void Stop();

	/// Latest-wins: replaces any frame not yet started on the wire. rgba = width*height*4 bytes. Never blocks.
	void SubmitFrame(uint32_t width, uint32_t height, const uint8_t* rgba, uint32_t stride_bytes, bool force_opaque);
	/// Queued in order; if the queue is full the oldest chunk is dropped (and logged). Never blocks.
	void SubmitAudio(uint32_t sample_rate, const int16_t* interleaved_stereo, uint32_t frames);
	void SubmitStatus(uint32_t ticks, uint64_t vclock);

	uint32_t FramesSent();
} // namespace Nfb
