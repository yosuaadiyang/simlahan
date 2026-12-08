from datetime import date, datetime
from datetime import timezone as dt_timezone

from users.mobile_api import list_value


def test_list_values_are_readable_dates_in_local_time():
    # 08:53 UTC = 15:53 WIB (TIME_ZONE Asia/Jakarta).
    moment = datetime(2026, 12, 5, 8, 53, 1, 281670, tzinfo=dt_timezone.utc)
    assert list_value(moment) == "05-12-2026 15:53"
    assert list_value(date(2027, 3, 7)) == "07-03-2027"
    assert list_value("Korwil A") == "Korwil A"
    assert list_value(None) == ""


def test_list_values_use_indonesian_number_separators():
    from decimal import Decimal

    assert list_value(Decimal("17712.78")) == "17.712,78"
    assert list_value(Decimal("150681.460")) == "150.681,46"
    assert list_value(Decimal("100.00")) == "100"
    assert list_value(2.5) == "2,5"
    assert list_value(2026) == 2026
