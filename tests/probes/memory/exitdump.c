/* SPDX-License-Identifier: MIT */
/* ATL ends with _exit, which skips jemalloc's own dump. */
#include <stddef.h>
#include <sys/syscall.h>
#include <unistd.h>

int mallctl(const char *name, void *old, size_t *old_size, void *new, size_t new_size);

void _exit(int status)
{
	mallctl("prof.dump", NULL, NULL, NULL, 0);
	syscall(SYS_exit_group, status);
	__builtin_unreachable();
}
