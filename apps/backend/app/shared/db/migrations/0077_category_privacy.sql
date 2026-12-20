-- 分类级隐私：锁定态下，标记为隐私的分类及其整棵子树从分类树与资源列表中隐藏。
ALTER TABLE categories ADD COLUMN private INTEGER NOT NULL DEFAULT 0;
