#ifndef BC_SELECTION_H
#define BC_SELECTION_H
#include "blindclock.h"

/* First geometric contact, independent of source health. Borrowed snapshot view. */
static inline const bc_view *bc_earliest(const bc_snapshot *s)
{
    const bc_view *best = 0;

    for (unsigned i = 0; i < s->count; i++) {
        const bc_view *v = &s->views[i];
        if (v->entry_ms < 0)
            continue;
        if (!best || v->entry_ms < best->entry_ms ||
            (v->entry_ms == best->entry_ms && v->object < best->object))
            best = v;
    }

    return best;
}
#endif
