from datetime import datetime, timedelta

FMT = "%Y-%m-%d %H:%M:%S"
DAY_START_HOUR = 6           # CA1 bắt đầu 06:00
WORK_MIN_PER_DAY = 2 * 450   # 2 ca x 450 phút làm việc = 900 phút/ngày


def to_dt(val) -> datetime:
    """Chuẩn hóa chuỗi ngày/giờ hoặc datetime về đối tượng datetime."""
    if isinstance(val, datetime):
        return val
    s = str(val).strip()
    if len(s) == 10:
        return datetime.strptime(s, "%Y-%m-%d")
    if len(s) == 16:
        return datetime.strptime(s, "%Y-%m-%d %H:%M")
    return datetime.strptime(s[:19], FMT)


def to_str(dt) -> str:
    """Chuyển datetime hoặc chuỗi về định dạng chuẩn ISO YYYY-MM-DD HH:MM:SS."""
    if isinstance(dt, str):
        dt = to_dt(dt)
    return dt.strftime(FMT)


def now_str() -> str:
    """Thời điểm hiện tại dạng chuẩn ISO."""
    return datetime.now().strftime(FMT)


def minutes_between(start, end) -> float:
    """Số phút giữa hai mốc thời gian."""
    return (to_dt(end) - to_dt(start)).total_seconds() / 60.0


def work_minutes_to_dt(start_day, m: float) -> datetime:
    """Đổi phút làm việc tính từ 06:00 ngày start_day sang thời điểm lịch."""
    base = to_dt(str(start_day)[:10]).replace(hour=DAY_START_HOUR, minute=0, second=0)
    day, within = divmod(float(m), WORK_MIN_PER_DAY)
    return base + timedelta(days=int(day), minutes=within)


def due_in_work_minutes(start_day, due_date) -> float:
    """Hạn giao (hết ngày làm việc của ngày giao) đổi ra phút làm việc."""
    days = (to_dt(str(due_date)[:10]) - to_dt(str(start_day)[:10])).days
    return float((days + 1) * WORK_MIN_PER_DAY)
