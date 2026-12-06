"""测试默认不碰系统回收站：SHFileOperationW 在 CI/无桌面会话里可能阻塞，且测试不该污染回收站。"""

import os

os.environ.setdefault('SM_RECYCLE_FILES', '0')
