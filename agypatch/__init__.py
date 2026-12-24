# -*- coding: utf-8 -*-
"""agy-prompt-patcher: Công cụ vá prompt 2 tầng cho Antigravity (Bản Tiếng Việt).

Tầng L0 (nội dung) nằm tại :mod:`agypatch.inject`, ghi tăng dần vào UserRules.
Tầng L3 (nhị phân) nằm tại :mod:`agypatch.engine`, ghi đè đẳng dài vào các slot
prompt Go nhúng trong ``language_server``. Mọi thao tác ghi đều yêu cầu cờ xác
nhận tường minh; import gói này không bao giờ chạm tới tệp trên đĩa.
"""
from __future__ import annotations

__version__ = "1.0.0"
__all__ = ["__version__"]
