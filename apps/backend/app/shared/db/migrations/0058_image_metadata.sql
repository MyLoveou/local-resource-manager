-- 图片元数据：ICC 描述、色彩空间、主色（供详情展示与按色筛选）
ALTER TABLE files ADD COLUMN icc_profile TEXT;
ALTER TABLE files ADD COLUMN color_space TEXT;
ALTER TABLE files ADD COLUMN dominant_color TEXT;
