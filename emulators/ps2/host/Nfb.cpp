#include "Nfb.h"

#include <atomic>
#include <cerrno>
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <cstring>
#include <deque>
#include <fcntl.h>
#include <mutex>
#include <poll.h>
#include <sys/socket.h>
#include <thread>
#include <unistd.h>

namespace
{
	constexpr size_t MAX_AUDIO_CHUNKS = 48; // ~0.5-1 s of 10-20 ms chunks

	int s_fd = -1;
	std::atomic<bool> s_stop{false};
	std::atomic<bool> s_dead{false}; // write side failed / peer gone
	std::thread s_writer, s_reader;

	std::mutex s_lock;
	std::condition_variable s_cv;
	std::vector<uint8_t> s_frame;    // full message (header + payload), empty = none pending
	std::vector<uint8_t> s_spare;    // recycled buffer
	std::deque<std::vector<uint8_t>> s_audio;
	std::vector<uint8_t> s_status;
	uint32_t s_seq = 0;
	std::atomic<uint32_t> s_frames_sent{0};
	uint64_t s_frames_dropped = 0, s_audio_dropped = 0;

	std::function<void(const Nfb::Record&)> s_on_record;
	std::function<void()> s_on_eof;
	std::once_flag s_eof_once;

	void FireEof()
	{
		std::call_once(s_eof_once, [] {
			if (s_on_eof)
				s_on_eof();
		});
	}

	inline void Put32(uint8_t* p, uint32_t v)
	{
		p[0] = uint8_t(v);
		p[1] = uint8_t(v >> 8);
		p[2] = uint8_t(v >> 16);
		p[3] = uint8_t(v >> 24);
	}

	void Header(std::vector<uint8_t>& m, uint32_t type, uint32_t len)
	{
		m.resize(12 + size_t(len));
		Put32(m.data(), Nfb::MAGIC);
		Put32(m.data() + 4, type);
		Put32(m.data() + 8, len);
	}

	// Writes a whole message. Once the first byte is out, keeps going (polling) so the stream never desyncs.
	bool WriteAll(const std::vector<uint8_t>& m)
	{
		size_t off = 0;
		while (off < m.size())
		{
			#ifdef MSG_NOSIGNAL
			const ssize_t n = ::send(s_fd, m.data() + off, m.size() - off, MSG_NOSIGNAL);
#else
			const ssize_t n = ::send(s_fd, m.data() + off, m.size() - off, 0);
#endif
			if (n > 0)
			{
				off += size_t(n);
				continue;
			}
			if (n < 0 && errno == ENOTSOCK)
			{
				const ssize_t w = ::write(s_fd, m.data() + off, m.size() - off);
				if (w > 0)
				{
					off += size_t(w);
					continue;
				}
				if (w < 0 && errno != EAGAIN && errno != EINTR)
					return false;
			}
			else if (n < 0 && errno != EAGAIN && errno != EINTR)
				return false;
			pollfd pfd{s_fd, POLLOUT, 0};
			::poll(&pfd, 1, 100);
			if (pfd.revents & (POLLERR | POLLNVAL))
				return false;
			if (s_stop.load() && off == 0)
				return true; // nothing started; fine to abandon
		}
		return true;
	}

	void WriterMain()
	{
		std::unique_lock<std::mutex> lk(s_lock);
		for (;;)
		{
			s_cv.wait(lk, [] { return s_stop.load() || !s_audio.empty() || !s_frame.empty() || !s_status.empty(); });
			if (s_dead.load())
				break;
			std::vector<uint8_t> msg;
			bool is_frame = false;
			if (!s_status.empty())
				msg.swap(s_status);
			else if (!s_audio.empty())
			{
				msg = std::move(s_audio.front());
				s_audio.pop_front();
			}
			else if (!s_frame.empty())
			{
				msg.swap(s_frame);
				is_frame = true;
			}
			else if (s_stop.load())
				break;
			else
				continue;

			lk.unlock();
			const bool ok = WriteAll(msg);
			lk.lock();
			if (!ok)
			{
				std::fprintf(stderr, "[nfb] write failed (%s); peer gone\n", std::strerror(errno));
				s_dead.store(true);
				lk.unlock();
				FireEof();
				return;
			}
			if (is_frame)
			{
				s_frames_sent.fetch_add(1);
				if (s_spare.capacity() < msg.capacity())
					s_spare.swap(msg);
			}
		}
	}

	void ReaderMain()
	{
		uint8_t buf[4096];
		size_t have = 0;
		while (!s_stop.load())
		{
			pollfd pfd{s_fd, POLLIN, 0};
			const int pr = ::poll(&pfd, 1, 200);
			if (pr <= 0)
				continue;
			const ssize_t n = ::read(s_fd, buf + have, sizeof(buf) - have);
			if (n == 0)
			{
				std::fprintf(stderr, "[nfb] fd EOF\n");
				break;
			}
			if (n < 0)
			{
				if (errno == EAGAIN || errno == EINTR)
					continue;
				std::fprintf(stderr, "[nfb] read error: %s\n", std::strerror(errno));
				break;
			}
			have += size_t(n);
			size_t off = 0;
			while (have - off >= 16)
			{
				Nfb::Record r;
				uint32_t w[4];
				for (int i = 0; i < 4; i++)
				{
					const uint8_t* p = buf + off + i * 4;
					w[i] = uint32_t(p[0]) | uint32_t(p[1]) << 8 | uint32_t(p[2]) << 16 | uint32_t(p[3]) << 24;
				}
				r = {w[0], w[1], w[2], w[3]};
				off += 16;
				if (s_on_record)
					s_on_record(r);
			}
			std::memmove(buf, buf + off, have - off);
			have -= off;
		}
		if (!s_stop.load())
			FireEof();
	}
} // namespace

bool Nfb::Start(int fd, std::function<void(const Record&)> on_record, std::function<void()> on_eof)
{
	s_fd = fd;
	s_on_record = std::move(on_record);
	s_on_eof = std::move(on_eof);
	const int fl = fcntl(fd, F_GETFL);
	if (fl < 0)
	{
		std::fprintf(stderr, "[nfb] fd %d is not open: %s\n", fd, std::strerror(errno));
		return false;
	}
	fcntl(fd, F_SETFL, fl | O_NONBLOCK);
	fcntl(fd, F_SETFD, fcntl(fd, F_GETFD) | FD_CLOEXEC);
	int sz = 4 << 20; // one frame per send where the OS allows it (ignored on pipes)
	setsockopt(fd, SOL_SOCKET, SO_SNDBUF, &sz, sizeof(sz));
#ifdef SO_NOSIGPIPE
	int one = 1;
	setsockopt(fd, SOL_SOCKET, SO_NOSIGPIPE, &one, sizeof(one));
#endif
	s_writer = std::thread(WriterMain);
	s_reader = std::thread(ReaderMain);
	return true;
}

void Nfb::Stop()
{
	if (s_fd < 0)
		return;
	// Give queued audio/status a moment to drain.
	for (int i = 0; i < 20; i++)
	{
		{
			std::lock_guard<std::mutex> lk(s_lock);
			if (s_audio.empty() && s_status.empty())
				break;
		}
		std::this_thread::sleep_for(std::chrono::milliseconds(10));
	}
	s_stop.store(true);
	s_cv.notify_all();
	if (s_writer.joinable())
		s_writer.join();
	if (s_reader.joinable())
		s_reader.join();
	if (s_frames_dropped || s_audio_dropped)
		std::fprintf(stderr, "[nfb] sent %u frames, dropped %llu frames (latest wins), %llu audio chunks\n",
			s_frames_sent.load(), (unsigned long long)s_frames_dropped, (unsigned long long)s_audio_dropped);
	s_fd = -1;
}

void Nfb::SubmitFrame(uint32_t width, uint32_t height, const uint8_t* rgba, uint32_t stride, bool force_opaque)
{
	if (s_fd < 0 || s_dead.load() || !width || !height)
		return;
	std::vector<uint8_t> m;
	{
		std::lock_guard<std::mutex> lk(s_lock);
		m.swap(s_spare);
	}
	const uint32_t row = width * 4;
	const uint32_t len = 12 + row * height;
	Header(m, MSG_FRAME, len);
	uint8_t* p = m.data() + 12;
	Put32(p, width);
	Put32(p + 4, height);
	uint8_t* dst = p + 12;
	for (uint32_t y = 0; y < height; y++)
	{
		const uint8_t* src = rgba + size_t(y) * stride;
		uint8_t* d = dst + size_t(y) * row;
		if (force_opaque)
		{
			for (uint32_t x = 0; x < width; x++)
			{
				uint32_t px;
				std::memcpy(&px, src + x * 4, 4);
				px |= 0xFF000000u; // little-endian: byte 3 = A
				std::memcpy(d + x * 4, &px, 4);
			}
		}
		else
			std::memcpy(d, src, row);
	}
	{
		std::lock_guard<std::mutex> lk(s_lock);
		Put32(p + 8, s_seq++);
		if (!s_frame.empty())
		{
			s_frames_dropped++;
			s_spare.swap(s_frame);
		}
		s_frame.swap(m);
	}
	s_cv.notify_one();
}

void Nfb::SubmitAudio(uint32_t sample_rate, const int16_t* samples, uint32_t frames)
{
	if (s_fd < 0 || s_dead.load() || !frames)
		return;
	std::vector<uint8_t> m;
	const uint32_t bytes = frames * 2 * 2;
	Header(m, MSG_AUDIO, 8 + bytes);
	Put32(m.data() + 12, sample_rate);
	Put32(m.data() + 16, 2);
	std::memcpy(m.data() + 20, samples, bytes); // host is little-endian (arm64/x64)
	{
		std::lock_guard<std::mutex> lk(s_lock);
		if (s_audio.size() >= MAX_AUDIO_CHUNKS)
		{
			s_audio.pop_front();
			if ((s_audio_dropped++ % 50) == 0)
				std::fprintf(stderr, "[nfb] audio queue full, dropped oldest chunk (%llu total)\n",
					(unsigned long long)s_audio_dropped);
		}
		s_audio.push_back(std::move(m));
	}
	s_cv.notify_one();
}

void Nfb::SubmitStatus(uint32_t ticks, uint64_t vclock)
{
	if (s_fd < 0 || s_dead.load())
		return;
	std::vector<uint8_t> m;
	Header(m, MSG_STATUS, 12);
	Put32(m.data() + 12, ticks);
	Put32(m.data() + 16, uint32_t(vclock));
	Put32(m.data() + 20, uint32_t(vclock >> 32));
	{
		std::lock_guard<std::mutex> lk(s_lock);
		s_status.swap(m);
	}
	s_cv.notify_one();
}

uint32_t Nfb::FramesSent()
{
	return s_frames_sent.load();
}
