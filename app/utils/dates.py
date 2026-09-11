import datetime
from enum import Enum
from zoneinfo import ZoneInfo
from typing import Optional, Union

class DateUtil:
    """Static utility class for datetime operations with timezone support."""
    
    class TZ(str, Enum):
        """Common timezone identifiers."""
        UTC = "UTC"
        GMT = "GMT"  # GMT+0:00
        
        # Asia
        SINGAPORE = "Asia/Singapore"  # GMT+8:00
        TOKYO = "Asia/Tokyo"  # GMT+9:00
        HONG_KONG = "Asia/Hong_Kong"  # GMT+8:00
        SHANGHAI = "Asia/Shanghai"  # GMT+8:00
        SEOUL = "Asia/Seoul"  # GMT+9:00
        DUBAI = "Asia/Dubai"  # GMT+4:00
        KOLKATA = "Asia/Kolkata"  # GMT+5:30
        
        # Europe
        LONDON = "Europe/London"  # GMT+0:00 / GMT+1:00 (BST)
        PARIS = "Europe/Paris"  # GMT+1:00 / GMT+2:00 (CEST)
        BERLIN = "Europe/Berlin"  # GMT+1:00 / GMT+2:00 (CEST)
        AMSTERDAM = "Europe/Amsterdam"  # GMT+1:00 / GMT+2:00 (CEST)
        ZURICH = "Europe/Zurich"  # GMT+1:00 / GMT+2:00 (CEST)
        
        # Americas
        NEW_YORK = "America/New_York"  # GMT-5:00 / GMT-4:00 (EDT)
        LOS_ANGELES = "America/Los_Angeles"  # GMT-8:00 / GMT-7:00 (PDT)
        CHICAGO = "America/Chicago"  # GMT-6:00 / GMT-5:00 (CDT)
        TORONTO = "America/Toronto"  # GMT-5:00 / GMT-4:00 (EDT)
        SAO_PAULO = "America/Sao_Paulo"  # GMT-3:00
        
        # Australia
        SYDNEY = "Australia/Sydney"  # GMT+10:00 / GMT+11:00 (AEDT)
        MELBOURNE = "Australia/Melbourne"  # GMT+10:00 / GMT+11:00 (AEDT)
        PERTH = "Australia/Perth"  # GMT+8:00
    
    class Readable(str, Enum):
        """Common readable datetime format strings."""
        # Long formats
        LONG = "%B %d, %Y at %I:%M %p"  # February 09, 2025 at 02:30 PM
        LONG_WITH_SECONDS = "%B %d, %Y at %I:%M:%S %p"  # February 09, 2025 at 02:30:45 PM
        LONG_24H = "%B %d, %Y at %H:%M"  # February 09, 2025 at 14:30
        LONG_24H_WITH_SECONDS = "%B %d, %Y at %H:%M:%S"  # February 09, 2025 at 14:30:45
        
        # Medium formats
        MEDIUM = "%b %d, %Y %I:%M %p"  # Feb 09, 2025 02:30 PM
        MEDIUM_WITH_SECONDS = "%b %d, %Y %I:%M:%S %p"  # Feb 09, 2025 02:30:45 PM
        MEDIUM_24H = "%b %d, %Y %H:%M"  # Feb 09, 2025 14:30
        MEDIUM_24H_WITH_SECONDS = "%b %d, %Y %H:%M:%S"  # Feb 09, 2025 14:30:45
        
        # Short formats
        SHORT = "%d/%m/%Y %I:%M %p"  # 09/02/2025 02:30 PM
        SHORT_WITH_SECONDS = "%d/%m/%Y %I:%M:%S %p"  # 09/02/2025 02:30:45 PM
        SHORT_24H = "%d/%m/%Y %H:%M"  # 09/02/2025 14:30
        SHORT_24H_WITH_SECONDS = "%d/%m/%Y %H:%M:%S"  # 09/02/2025 14:30:45
        
        # Date only
        DATE_LONG = "%B %d, %Y"  # February 09, 2025
        DATE_MEDIUM = "%b %d, %Y"  # Feb 09, 2025
        DATE_SHORT = "%d/%m/%Y"  # 09/02/2025
        DATE_ISO = "%Y-%m-%d"  # 2025-02-09
        
        # Time only
        TIME_12H = "%I:%M %p"  # 02:30 PM
        TIME_24H = "%H:%M"  # 14:30
        TIME_WITH_SECONDS_12H = "%I:%M:%S %p"  # 02:30:45 PM
        TIME_WITH_SECONDS_24H = "%H:%M:%S"  # 14:30:45
        
        ISO = "ISO"  # Special case for ISO format
    
    @staticmethod
    def now(tz: Optional[Union[TZ, str]] = None) -> datetime.datetime:
        """
        Get the current datetime in UTC or converted to a specific timezone.
        
        Args:
            tz: Optional timezone to convert to. If None, returns UTC.
        
        Returns:
            Timezone-aware datetime object.
        
        Examples:
            >>> DateUtil.now()  # Current time in UTC
            >>> DateUtil.now(DateUtil.TZ.SINGAPORE)  # Current time in Singapore
        """
        utc_now = datetime.datetime.now(datetime.timezone.utc)
        
        if tz is None:
            return utc_now
        
        return DateUtil.toTz(utc_now, tz)
    
    @staticmethod
    def toTz(dt: datetime.datetime, tz: Union[TZ, str]) -> datetime.datetime:
        """
        Convert a datetime to a specific timezone.
        
        Args:
            dt: Datetime to convert (if naive, assumes UTC).
            tz: Target timezone.
        
        Returns:
            Datetime converted to the target timezone.
        
        Examples:
            >>> utc_time = DateUtil.now()
            >>> DateUtil.toTz(utc_time, DateUtil.TZ.SINGAPORE)
        """
        # If the datetime is naive, assume it's UTC and make it aware
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        
        # Convert timezone enum to string if needed
        tz_str = tz.value if isinstance(tz, DateUtil.TZ) else tz
        
        return dt.astimezone(ZoneInfo(tz_str))
    
    @staticmethod
    def makeAware(dt: datetime.datetime, tz: Union[TZ, str] = TZ.UTC) -> datetime.datetime:
        """
        Make a naive datetime timezone-aware.
        
        Args:
            dt: Naive datetime to make aware.
            tz: Timezone to assign (default: UTC).
        
        Returns:
            Timezone-aware datetime.
        
        Examples:
            >>> naive_dt = datetime.datetime(2025, 2, 9, 14, 30)
            >>> DateUtil.makeAware(naive_dt, DateUtil.TZ.SINGAPORE)
        """
        if dt.tzinfo is not None:
            return dt  # Already aware
        
        tz_str = tz.value if isinstance(tz, DateUtil.TZ) else tz
        return dt.replace(tzinfo=ZoneInfo(tz_str))
    
    @staticmethod
    def daysBetween(dt1: datetime.datetime, dt2: datetime.datetime) -> float:
        """
        Calculate the number of days between two datetimes.
        
        Args:
            dt1: First datetime.
            dt2: Second datetime.
        
        Returns:
            Number of days (can be negative if dt1 > dt2).
        
        Examples:
            >>> dt1 = datetime.datetime(2025, 2, 1, tzinfo=datetime.timezone.utc)
            >>> dt2 = datetime.datetime(2025, 2, 9, tzinfo=datetime.timezone.utc)
            >>> DateUtil.daysBetween(dt1, dt2)
            8.0
        """
        delta = dt2 - dt1
        return delta.total_seconds() / 86400  # 86400 seconds in a day
    
    @staticmethod
    def hoursBetween(dt1: datetime.datetime, dt2: datetime.datetime) -> float:
        """
        Calculate the number of hours between two datetimes.
        
        Args:
            dt1: First datetime.
            dt2: Second datetime.
        
        Returns:
            Number of hours (can be negative if dt1 > dt2).
        
        Examples:
            >>> dt1 = datetime.datetime(2025, 2, 9, 12, 0, tzinfo=datetime.timezone.utc)
            >>> dt2 = datetime.datetime(2025, 2, 9, 14, 30, tzinfo=datetime.timezone.utc)
            >>> DateUtil.hoursBetween(dt1, dt2)
            2.5
        """
        delta = dt2 - dt1
        return delta.total_seconds() / 3600  # 3600 seconds in an hour
    
    @staticmethod
    def minutesBetween(dt1: datetime.datetime, dt2: datetime.datetime) -> float:
        """
        Calculate the number of minutes between two datetimes.
        
        Args:
            dt1: First datetime.
            dt2: Second datetime.
        
        Returns:
            Number of minutes (can be negative if dt1 > dt2).
        
        Examples:
            >>> dt1 = datetime.datetime(2025, 2, 9, 14, 0, tzinfo=datetime.timezone.utc)
            >>> dt2 = datetime.datetime(2025, 2, 9, 14, 30, tzinfo=datetime.timezone.utc)
            >>> DateUtil.minutesBetween(dt1, dt2)
            30.0
        """
        delta = dt2 - dt1
        return delta.total_seconds() / 60  # 60 seconds in a minute
    
    @staticmethod
    def secondsBetween(dt1: datetime.datetime, dt2: datetime.datetime) -> float:
        """
        Calculate the number of seconds between two datetimes.
        
        Args:
            dt1: First datetime.
            dt2: Second datetime.
        
        Returns:
            Number of seconds (can be negative if dt1 > dt2).
        
        Examples:
            >>> dt1 = datetime.datetime(2025, 2, 9, 14, 30, 0, tzinfo=datetime.timezone.utc)
            >>> dt2 = datetime.datetime(2025, 2, 9, 14, 30, 45, tzinfo=datetime.timezone.utc)
            >>> DateUtil.secondsBetween(dt1, dt2)
            45.0
        """
        delta = dt2 - dt1
        return delta.total_seconds()
    
    @staticmethod
    def readable(
        dt: datetime.datetime,
        format: Union[Readable, str] = Readable.MEDIUM,
        tz: Optional[Union[TZ, str]] = None
    ) -> str:
        """
        Format a datetime as a human-readable string.
        
        Args:
            dt: Datetime to format.
            format: Format string or Readable enum.
            tz: Optional timezone to convert to before formatting.
        
        Returns:
            Formatted datetime string.
        
        Examples:
            >>> dt = DateUtil.now()
            >>> DateUtil.readable(dt, DateUtil.Readable.LONG)
            'February 09, 2025 at 02:30 PM'
            >>> DateUtil.readable(dt, DateUtil.Readable.SHORT_24H, DateUtil.TZ.SINGAPORE)
            '09/02/2025 22:30'
        """
        # Convert to target timezone if specified
        if tz is not None:
            dt = DateUtil.toTz(dt, tz)
        
        # Get format string
        format_str = format.value if isinstance(format, DateUtil.Readable) else format
        
        return dt.strftime(format_str) if format_str != DateUtil.Readable.ISO.value else dt.isoformat()
    
    @staticmethod
    def fromISO(iso_string: str) -> datetime.datetime:
        """
        Parse an ISO format datetime string.
        
        Args:
            iso_string: ISO format datetime string.
        
        Returns:
            Timezone-aware datetime object.
        
        Examples:
            >>> DateUtil.fromISO("2025-02-09T14:30:00+00:00")
        """
        return datetime.datetime.fromisoformat(iso_string)
    
    @staticmethod
    def toISO(dt: datetime.datetime) -> str:
        """
        Convert a datetime to ISO format string.
        
        Args:
            dt: Datetime to convert.
        
        Returns:
            ISO format string.
        
        Examples:
            >>> dt = DateUtil.now()
            >>> DateUtil.toISO(dt)
            '2025-02-09T14:30:00+00:00'
        """
        return dt.isoformat()
    
    @staticmethod
    def getTimezoneOffset(tz: Union[TZ, str], at: Optional[datetime.datetime] = None) -> str:
        """
        Get the GMT offset string for a timezone at a specific time.
        
        Args:
            tz: Timezone to check.
            at: Datetime to check offset at (default: now).
        
        Returns:
            GMT offset string (e.g., "GMT+8:00", "GMT-5:00").
        
        Examples:
            >>> DateUtil.getTimezoneOffset(DateUtil.TZ.SINGAPORE)
            'GMT+8:00'
            >>> DateUtil.getTimezoneOffset(DateUtil.TZ.NEW_YORK)
            'GMT-5:00'
        """
        if at is None:
            at = DateUtil.now()
        
        tz_str = tz.value if isinstance(tz, DateUtil.TZ) else tz
        localized = at.astimezone(ZoneInfo(tz_str))
        
        offset = localized.utcoffset()
        if offset is None:
            return "GMT+0:00"
        
        total_seconds = int(offset.total_seconds())
        hours, remainder = divmod(abs(total_seconds), 3600)
        minutes = remainder // 60
        
        sign = "+" if total_seconds >= 0 else "-"
        return f"GMT{sign}{hours}:{minutes:02d}"