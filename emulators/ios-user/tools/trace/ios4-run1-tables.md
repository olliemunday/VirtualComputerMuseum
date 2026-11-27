| # | xnu name (SDK) | 4.2.1 libSystem caller (lr symbol) | calls | boot | unlock2 | settings | home |
|---|---|---|---|---|---|---|---|
| 1 | exit | __exit | 29 | 27 | 0 | 0 | 0 |
| 2 | fork | _fork | 44 | 42 | 0 | 2 | 0 |
| 3 | read | _read | 8028 | 7497 | 32 | 31 | 130 |
| 4 | write | _write | 644 | 460 | 0 | 3 | 23 |
| 5 | open | _open | 2054 | 1653 | 24 | 102 | 28 |
| 6 | close | _close | 5137 | 4871 | 16 | 94 | 22 |
| 7 | wait4 | ___wait4 | 6 | 6 | 0 | 0 | 0 |
| 10 | unlink | ___unlink | 75 | 74 | 0 | 0 | 0 |
| 12 | chdir | _chdir | 7 | 7 | 0 | 0 | 0 |
| 13 | fchdir | _fchdir | 4 | 4 | 0 | 0 | 0 |
| 15 | chmod | ___chmod | 48 | 45 | 0 | 1 | 1 |
| 16 | chown | _chown | 21 | 19 | 0 | 1 | 1 |
| 20 | getpid | _getpid | 138 | 132 | 0 | 6 | 0 |
| 23 | setuid | _setuid | 22 | 20 | 0 | 2 | 0 |
| 24 | getuid | _getuid | 4856 | 4403 | 23 | 188 | 113 |
| 25 | geteuid | _geteuid | 2388 | 2149 | 26 | 148 | 34 |
| 26 | ptrace | _ptrace | 1 | 1 | 0 | 0 | 0 |
| 27 | recvmsg | _recvmsg | 195 | 183 | 0 | 0 | 0 |
| 28 | sendmsg | _sendmsg | 4 | 4 | 0 | 0 | 0 |
| 29 | recvfrom | _recvfrom | 1202 | 1183 | 0 | 8 | 0 |
| 30 | accept | _accept | 119 | 118 | 0 | 1 | 0 |
| 31 | getpeername | _getpeername | 42 | 41 | 0 | 0 | 0 |
| 32 | getsockname | _getsockname | 45 | 43 | 0 | 0 | 0 |
| 33 | access | _access | 353 | 335 | 2 | 8 | 4 |
| 34 | chflags | _chflags | 18 | 18 | 0 | 0 | 0 |
| 36 | sync | _sync | 9 | 4 | 0 | 0 | 0 |
| 37 | kill | _syscall | 29 | 27 | 0 | 0 | 0 |
| 39 | getppid | _getppid | 40 | 38 | 0 | 2 | 0 |
| 41 | dup | _dup | 24 | 24 | 0 | 0 | 0 |
| 42 | pipe | _pipe | 41 | 39 | 0 | 2 | 0 |
| 43 | getegid | _getegid | 144 | 135 | 0 | 7 | 2 |
| 46 | sigaction | ___sigaction | 1665 | 1585 | 0 | 80 | 0 |
| 47 | getgid | _getgid | 418 | 368 | 4 | 4 | 4 |
| 48 | sigprocmask | _sigprocmask | 454 | 371 | 0 | 83 | 0 |
| 50 | setlogin | ___setlogin | 22 | 20 | 0 | 2 | 0 |
| 54 | ioctl | ___ioctl | 2435 | 1156 | 18 | 51 | 122 |
| 58 | readlink | _readlink | 20 | 19 | 0 | 1 | 0 |
| 59 | execve | _execve | 13 | 13 | 0 | 0 | 0 |
| 60 | umask | _umask | 25 | 25 | 0 | 0 | 0 |
| 66 | vfork | _vfork | 4 | 4 | 0 | 0 | 0 |
| 73 | munmap | _munmap | 1273 | 834 | 54 | 129 | 45 |
| 75 | madvise | _posix_madvise | 1356 | 1203 | 12 | 103 | 26 |
| 89 | getdtablesize | _getdtablesize | 2 | 2 | 0 | 0 | 0 |
| 90 | dup2 | _dup2 | 87 | 83 | 0 | 4 | 0 |
| 92 | fcntl | ___fcntl | 1746 | 1676 | 8 | 24 | 17 |
| 93 | select | _select$DARWIN_EXTSN | 1596 | 1191 | 5 | 13 | 53 |
| 95 | fsync | _fsync | 55 | 52 | 0 | 1 | 1 |
| 96 | setpriority | _setpriority | 2 | 1 | 0 | 0 | 1 |
| 97 | socket | _socket | 634 | 618 | 0 | 1 | 0 |
| 98 | connect | _connect | 144 | 142 | 0 | 1 | 0 |
| 104 | bind | _bind | 48 | 48 | 0 | 0 | 0 |
| 105 | setsockopt | _setsockopt | 529 | 519 | 0 | 2 | 0 |
| 106 | listen | _listen | 23 | 23 | 0 | 0 | 0 |
| 116 | gettimeofday | ___gettimeofday | 179 | 59 | 7 | 5 | 4 |
| 118 | getsockopt | _getsockopt | 80 | 78 | 0 | 0 | 0 |
| 121 | writev | _writev | 2 | 2 | 0 | 0 | 0 |
| 123 | fchown | _fchown | 14 | 13 | 0 | 0 | 0 |
| 124 | fchmod | ___fchmod | 14 | 13 | 0 | 0 | 0 |
| 126 | setreuid | _setreuid | 32 | 32 | 0 | 0 | 0 |
| 127 | setregid | _setregid | 32 | 32 | 0 | 0 | 0 |
| 128 | rename | ___rename | 38 | 31 | 0 | 4 | 1 |
| 131 | flock | _flock | 18 | 18 | 0 | 0 | 0 |
| 133 | sendto | _sendto | 1170 | 1150 | 0 | 8 | 0 |
| 134 | shutdown | _shutdown | 3 | 3 | 0 | 0 | 0 |
| 135 | socketpair | _socketpair | 120 | 115 | 0 | 3 | 0 |
| 136 | mkdir | _mkdir | 36 | 35 | 0 | 0 | 1 |
| 137 | rmdir | ___rmdir | 2 | 2 | 0 | 0 | 0 |
| 142 | gethostuuid | _gethostuuid | 2 | 2 | 0 | 0 | 0 |
| 147 | setsid | _setsid | 40 | 38 | 0 | 2 | 0 |
| 153 | pread | _pread | 450 | 434 | 2 | 6 | 4 |
| 154 | pwrite | _pwrite | 106 | 106 | 0 | 0 | 0 |
| 167 | mount | _mount | 2 | 2 | 0 | 0 | 0 |
| 181 | setgid | _setgid | 21 | 19 | 0 | 2 | 0 |
| 183 | seteuid | _seteuid | 2 | 2 | 0 | 0 | 0 |
| 184 | sigreturn | ___sigreturn | 11 | 11 | 0 | 0 | 0 |
| 194 | getrlimit | ___getrlimit | 47 | 45 | 0 | 2 | 0 |
| 195 | setrlimit | ___setrlimit | 8 | 8 | 0 | 0 | 0 |
| 197 | mmap | ___mmap | 2261 | 1693 | 70 | 231 | 55 |
| 199 | lseek | _lseek | 65 | 65 | 0 | 0 | 0 |
| 201 | ftruncate | _ftruncate | 15 | 15 | 0 | 0 | 0 |
| 202 | sysctl | ___sysctl | 2320 | 2164 | 8 | 55 | 16 |
| 220 | getattrlist | _getattrlist | 77 | 72 | 0 | 5 | 0 |
| 230 | poll | _poll | 6 | 6 | 0 | 0 | 0 |
| 240 | listxattr | _listxattr | 4 | 4 | 0 | 0 | 0 |
| 243 | initgroups | _syscall | 21 | 19 | 0 | 2 | 0 |
| 244 | posix_spawn | ___posix_spawn | 39 | 37 | 0 | 2 | 0 |
| 266 | shm_open | _shm_open | 88 | 83 | 0 | 5 | 0 |
| 267 | shm_unlink | _shm_unlink | 10 | 10 | 0 | 0 | 0 |
| 268 | sem_open | _sem_open | 3 | 3 | 0 | 0 | 0 |
| 271 | sem_wait | _sem_wait | 3 | 3 | 0 | 0 | 0 |
| 273 | sem_post | _sem_post | 3 | 3 | 0 | 0 | 0 |
| 294 | shared_region_check_np | dyld | 50 | 48 | 0 | 2 | 0 |
| 295 | shared_region_map_np (1504) | dyld | 1 | 1 | 0 | 0 | 0 |
| 327 | issetugid | _issetugid | 149 | 143 | 0 | 6 | 0 |
| 331 | __disable_threadsignal | ___disable_threadsignal | 164 | 96 | 3 | 7 | 6 |
| 333 | __pthread_canceled | ___pthread_canceled | 10 | 10 | 0 | 0 | 0 |
| 334 | __semwait_signal | ___semwait_signal | 1002 | 583 | 22 | 2 | 47 |
| 336 | proc_info | ___proc_info | 95 | 85 | 0 | 1 | 7 |
| 338 | stat64 | _stat | 5118 | 4712 | 5 | 321 | 73 |
| 339 | fstat64 | _fstat | 1600 | 1394 | 18 | 82 | 2 |
| 340 | lstat64 | _lstat | 488 | 384 | 2 | 93 | 7 |
| 344 | getdirentries64 | ___getdirentries64 | 451 | 430 | 0 | 21 | 0 |
| 345 | statfs64 | _statfs | 32 | 32 | 0 | 0 | 0 |
| 346 | fstatfs64 | _fstatfs | 240 | 231 | 0 | 9 | 0 |
| 347 | getfsstat64 | _getfsstat | 4 | 4 | 0 | 0 | 0 |
| 360 | bsdthread_create | ___bsdthread_create | 118 | 115 | 1 | 1 | 0 |
| 361 | bsdthread_terminate | ___bsdthread_terminate | 164 | 96 | 3 | 7 | 6 |
| 362 | kqueue | _kqueue | 60 | 56 | 0 | 3 | 0 |
| 363 | kevent | _kevent | 5501 | 4400 | 44 | 127 | 171 |
| 366 | bsdthread_register | ___bsdthread_register | 78 | 74 | 0 | 4 | 0 |
| 367 | workq_open | ___workq_open | 31 | 29 | 0 | 2 | 0 |
| 368 | workq_kernreturn | ___workq_kernreturn | 4001 | 3311 | 26 | 104 | 108 |
| 372 | thread_selfid | ___thread_selfid | 372 | 304 | 4 | 14 | 13 |
| 381 | __mac_syscall | ___sandbox_ms | 356 | 289 | 7 | 22 | 7 |
| 396 | read_nocancel | _read$NOCANCEL | 502 | 481 | 0 | 17 | 0 |
| 397 | write_nocancel | _write$NOCANCEL | 118 | 118 | 0 | 0 | 0 |
| 398 | open_nocancel | _open$NOCANCEL | 644 | 611 | 0 | 29 | 1 |
| 399 | close_nocancel | _close$NOCANCEL | 747 | 710 | 0 | 28 | 0 |
| 400 | wait4_nocancel | _wait4 | 22 | 20 | 0 | 0 | 0 |
| 401 | recvmsg_nocancel | _recvmsg$NOCANCEL | 86 | 68 | 0 | 9 | 6 |
| 402 | sendmsg_nocancel | _sendmsg$NOCANCEL | 82942 | 82930 | 0 | 6 | 4 |
| 403 | recvfrom_nocancel | _recvfrom$NOCANCEL | 156 | 150 | 0 | 0 | 0 |
| 406 | fcntl_nocancel | ___fcntl_nocancel | 346 | 335 | 0 | 11 | 0 |
| 407 | select_nocancel | _select$DARWIN_EXTSN$NOCANCEL | 72 | 65 | 0 | 3 | 2 |
| 409 | connect_nocancel | _connect$NOCANCEL | 14 | 14 | 0 | 0 | 0 |
| 413 | sendto_nocancel | _sendto$NOCANCEL | 90 | 86 | 0 | 0 | 0 |
| 430 | pid_suspend (iOS; SDK says fileport_makeport) | _pid_suspend | 1 | 0 | 0 | 0 | 1 |
| 434 | pid_hibernate (iOS; SDK says pid_resume) | _pid_hibernate | 3 | 1 | 1 | 0 | 1 |
| 435 | pid_shutdown_sockets (iOS; SDK says pid_hibernate) | _pid_shutdown_sockets | 1 | 0 | 0 | 0 | 1 |

| trap | name | calls | boot | unlock2 | settings | home |
|---|---|---|---|---|---|---|
| -94 | mk_timer_cancel_trap | 25 | 25 | 0 | 0 | 0 |
| -93 | mk_timer_arm_trap | 2139 | 1004 | 152 | 154 | 85 |
| -92 | mk_timer_destroy_trap | 13 | 13 | 0 | 0 | 0 |
| -91 | mk_timer_create_trap | 135 | 129 | 0 | 6 | 0 |
| -89 | mach_timebase_info_trap | 122 | 106 | 3 | 10 | 0 |
| -61 | thread_switch | 519 | 517 | 1 | 1 | 0 |
| -59 | swtch_pri | 2 | 2 | 0 | 0 | 0 |
| -46 | pid_for_task | 17 | 12 | 2 | 0 | 1 |
| -44 | task_name_for_pid | 1162 | 1053 | 2 | 67 | 7 |
| -39 | semaphore_timedwait_signal_trap | 491 | 245 | 221 | 16 | 0 |
| -37 | semaphore_wait_signal_trap | 216 | 174 | 7 | 3 | 3 |
| -36 | semaphore_wait_trap | 1161 | 814 | 231 | 24 | 11 |
| -35 | semaphore_signal_thread_trap | 344 | 304 | 3 | 2 | 2 |
| -34 | semaphore_signal_all_trap | 19 | 13 | 2 | 0 | 0 |
| -33 | semaphore_signal_trap | 379 | 321 | 8 | 5 | 9 |
| -31 | mach_msg_trap | 74988 | 52415 | 1922 | 3900 | 2416 |
| -29 | host_self_trap | 700 | 628 | 3 | 22 | 15 |
| -28 | task_self_trap | 260 | 252 | 0 | 8 | 0 |
| -27 | thread_self_trap | 250 | 235 | 0 | 15 | 0 |
| -26 | mach_reply_port | 554 | 493 | 2 | 21 | 11 |
| -3 | mach_absolute_time (ARM fast trap; lr = libSystem _mach_absolute_time) | 27567 | 19252 | 1783 | 1204 | 654 |
