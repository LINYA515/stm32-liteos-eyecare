#ifndef TEST_STUB_GUARD_H
#define TEST_STUB_GUARD_H
/* State-machine regression has no hardware watchdog. */
#define BSP_Guard_Beat(task) ((void)(task))
#endif
