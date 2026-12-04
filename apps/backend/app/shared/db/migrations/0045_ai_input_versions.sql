ALTER TABLE image_ai_results ADD COLUMN input_key TEXT;
ALTER TABLE image_ai_results ADD COLUMN attempt_key TEXT;
ALTER TABLE ai_documents ADD COLUMN input_key TEXT;
ALTER TABLE ai_index_stage_vectors ADD COLUMN input_key TEXT;
ALTER TABLE ai_vectors ADD COLUMN input_key TEXT;
