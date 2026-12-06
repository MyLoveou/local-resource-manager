-- 0040 · 刮削目标按季区分

-- 一个资源可以同时有「作品级」和「某一季」两类刮削任务，任务必须记住自己的目标，
-- 否则「查看候选」会把季级搜索的结果当成作品级复用。
ALTER TABLE scrape_jobs ADD COLUMN season INTEGER;
CREATE INDEX IF NOT EXISTS idx_scrape_jobs_resource_season
  ON scrape_jobs(resource_id, season);

-- 季也有「刮过没有」和「来源」：详情页的未刮角标不能只看 catalog/封面是否为空。
ALTER TABLE seasons ADD COLUMN scraped_source TEXT;
ALTER TABLE seasons ADD COLUMN last_scraped_at TEXT;
