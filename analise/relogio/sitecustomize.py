# Relógio falso: com FAKE_NOW=2027-03-28T04:00:00 (hora de Brasília) o Python acha que é aquele instante. Só para teste.
import os
_f=os.environ.get("FAKE_NOW")
if _f:
    import datetime as _dt
    _real_dt=_dt.datetime; _real_d=_dt.date
    _base=_real_dt.fromisoformat(_f)              # hora de Brasília (UTC-3)
    _utc=_base.replace(tzinfo=_dt.timezone(_dt.timedelta(hours=-3))).astimezone(_dt.timezone.utc)
    class datetime(_real_dt):
        @classmethod
        def now(cls,tz=None):
            v=_utc.astimezone(tz) if tz else _base
            return cls(v.year,v.month,v.day,v.hour,v.minute,v.second,v.microsecond,tzinfo=v.tzinfo,fold=v.fold)
        @classmethod
        def utcnow(cls):
            v=_utc.replace(tzinfo=None); return cls(v.year,v.month,v.day,v.hour,v.minute,v.second)
        @classmethod
        def today(cls): return cls.now()
    class date(_real_d):
        @classmethod
        def today(cls): return cls(_base.year,_base.month,_base.day)
    _dt.datetime=datetime; _dt.date=date
