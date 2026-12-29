写一个函数 `free_slots(bookings, day_start, day_end, min_minutes=30)`，放在 `slots.py`。

- 时间都是当天的分钟数（整数），`bookings` 是 `(开始, 结束)` 的列表。
- 返回工作时间内的空闲时段，格式同上，按时间排序。
- 时长不少于 `min_minutes` 的才算。
- `bookings` 可能无序、重叠，也可能部分或全部落在工作时间之外。
- 不能修改传入的列表。函数签名不能改，只用标准库。
