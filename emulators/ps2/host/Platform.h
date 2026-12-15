// Platform specifics for computeum-ps2. Everything OS-dependent that is not plain POSIX lives behind this.
#pragma once

namespace Platform
{
	/// Run the main-thread loop (macOS: CFRunLoop, so dispatch_sync to the main queue keeps working)
	/// until QuitMainLoop() is called from any thread.
	void RunMainLoop();
	void QuitMainLoop();

	/// Map a JIT page, write `mov w0,#42; ret` (or the x64 equivalent), execute it.
	/// Returns 0 on success; prints what happened to stderr.
	int JitProbe();
} // namespace Platform
