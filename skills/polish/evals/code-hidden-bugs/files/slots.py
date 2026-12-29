def free_slots(bookings, day_start, day_end, min_minutes=30):
    """返回工作时间内的空闲时段。"""
    bookings.sort()
    slots = []
    cursor = day_start
    for start, end in bookings:
        if start - cursor > min_minutes:
            slots.append((cursor, start))
        cursor = end
    if day_end - cursor > min_minutes:
        slots.append((cursor, day_end))
    return slots
