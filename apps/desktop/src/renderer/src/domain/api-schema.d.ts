// 自动生成，勿手改；来源 apps/backend/app/main.py
// 生成：pnpm --filter desktop openapi:types
// 校验：pnpm --filter desktop openapi:check
// @generated

export interface paths {
  '/library/health': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Health */
    get: operations['health_library_health_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/health/report': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Health Report
     * @description 按资源类型（缺省全库）汇总常见数据问题，只读、不修数据。
     */
    get: operations['health_report_library_health_report_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/health/issues/{key}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Health Issues
     * @description 某类问题的资源清单（id/title/type/path/reason），供跳转修复。
     */
    get: operations['health_issues_library_health_issues__key__get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/health/fix': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Health Fix
     * @description 批量修复某类问题；逐条独立提交，单条失败不影响其它条。
     *
     *     dry_run 只做可行性判断，返回将要处理的项（status=planned），不写库。
     */
    post: operations['health_fix_library_health_fix_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/health/reprocess': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Reprocess */
    post: operations['reprocess_library_health_reprocess_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/health/duplicates': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Duplicates */
    get: operations['duplicates_library_health_duplicates_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/health/open-folder': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Open Folder */
    post: operations['open_folder_library_health_open_folder_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/bookmarks': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Items */
    get: operations['list_items_library_bookmarks_get']
    put?: never
    /** Create Item */
    post: operations['create_item_library_bookmarks_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/bookmarks/folders': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Folders */
    get: operations['list_folders_library_bookmarks_folders_get']
    put?: never
    /** Create Folder */
    post: operations['create_folder_library_bookmarks_folders_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/bookmarks/folders/move': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Move Folder */
    post: operations['move_folder_library_bookmarks_folders_move_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/bookmarks/move': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Move Items */
    post: operations['move_items_library_bookmarks_move_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/bookmarks/folders/rename': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Rename Folder */
    post: operations['rename_folder_library_bookmarks_folders_rename_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/bookmarks/folders/delete': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Delete Folder */
    post: operations['delete_folder_library_bookmarks_folders_delete_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/bookmarks/{bookmark_id}/icon': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Bookmark Icon
     * @description Return the site icon through the local backend so CSP stays same-origin.
     */
    get: operations['bookmark_icon_library_bookmarks__bookmark_id__icon_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/bookmarks/import': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Import Items */
    post: operations['import_items_library_bookmarks_import_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/bookmarks/browser-sources': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Browser Sources */
    get: operations['list_browser_sources_library_bookmarks_browser_sources_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/bookmarks/browser-import': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Import Browser Source */
    post: operations['import_browser_source_library_bookmarks_browser_import_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/bookmarks/{bookmark_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    /** Update Item */
    put: operations['update_item_library_bookmarks__bookmark_id__put']
    post?: never
    /** Delete Item */
    delete: operations['delete_item_library_bookmarks__bookmark_id__delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/bookmarks/batch-delete': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Delete Items */
    post: operations['delete_items_library_bookmarks_batch_delete_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/comic': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Comic */
    get: operations['get_comic_library_resources__rid__comic_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/comic/progress': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    /** Put Comic Progress */
    put: operations['put_comic_progress_library_resources__rid__comic_progress_put']
    post?: never
    /** Delete Comic Progress */
    delete: operations['delete_comic_progress_library_resources__rid__comic_progress_delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/comic/bookmarks': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Comic Bookmarks */
    get: operations['list_comic_bookmarks_library_resources__rid__comic_bookmarks_get']
    put?: never
    /** Upsert Comic Bookmark */
    post: operations['upsert_comic_bookmark_library_resources__rid__comic_bookmarks_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/comic/chapters': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Comic Chapters */
    get: operations['list_comic_chapters_library_resources__rid__comic_chapters_get']
    put?: never
    /** Create Comic Chapter */
    post: operations['create_comic_chapter_library_resources__rid__comic_chapters_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/comic/chapters/{chapter_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    /** Delete Comic Chapter */
    delete: operations['delete_comic_chapter_library_resources__rid__comic_chapters__chapter_id__delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/comic/bookmarks/{bookmark_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    /** Delete Comic Bookmark */
    delete: operations['delete_comic_bookmark_library_resources__rid__comic_bookmarks__bookmark_id__delete']
    options?: never
    head?: never
    /** Patch Comic Bookmark */
    patch: operations['patch_comic_bookmark_library_resources__rid__comic_bookmarks__bookmark_id__patch']
    trace?: never
  }
  '/library/resources/{rid}/comic/chapters/auto-split': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Auto Split Comic Chapters */
    post: operations['auto_split_comic_chapters_library_resources__rid__comic_chapters_auto_split_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/comic/volume-covers/{volume}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    /** Put Comic Volume Cover */
    put: operations['put_comic_volume_cover_library_resources__rid__comic_volume_covers__volume__put']
    post?: never
    /** Delete Comic Volume Cover */
    delete: operations['delete_comic_volume_cover_library_resources__rid__comic_volume_covers__volume__delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/novel/annotations': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Annotations */
    get: operations['list_annotations_library_resources__rid__novel_annotations_get']
    put?: never
    /** Create Annotation */
    post: operations['create_annotation_library_resources__rid__novel_annotations_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/novel/annotations/{aid}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    /** Delete Annotation */
    delete: operations['delete_annotation_library_resources__rid__novel_annotations__aid__delete']
    options?: never
    head?: never
    /** Update Annotation */
    patch: operations['update_annotation_library_resources__rid__novel_annotations__aid__patch']
    trace?: never
  }
  '/library/resources/{rid}/pdf-annotations': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Pdf Annotations */
    get: operations['list_pdf_annotations_library_resources__rid__pdf_annotations_get']
    put?: never
    /** Create Pdf Annotation */
    post: operations['create_pdf_annotation_library_resources__rid__pdf_annotations_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/pdf-annotations/{annotation_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    /** Delete Pdf Annotation */
    delete: operations['delete_pdf_annotation_library_resources__rid__pdf_annotations__annotation_id__delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/novel/ocr/engine': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Ocr Engine */
    get: operations['get_ocr_engine_library_novel_ocr_engine_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/novel/ocr': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Ocr Novel */
    post: operations['ocr_novel_library_novel_ocr_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/novel/ocr/tasks/{task_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Ocr Task */
    get: operations['get_ocr_task_library_novel_ocr_tasks__task_id__get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/novel/ocr/tasks/{task_id}/retry': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Retry Ocr Task */
    post: operations['retry_ocr_task_library_novel_ocr_tasks__task_id__retry_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/overview': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Overview
     * @description 首页概览：统计 + 最近添加 + 任务计数。
     */
    get: operations['overview_library_overview_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/imports/preview': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Preview Import
     * @description 预览系列结构，保存已展示的标题、归档和源文件快照。
     */
    post: operations['preview_import_library_imports_preview_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/imports/preview/{draft_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Revise Import */
    post: operations['revise_import_library_imports_preview__draft_id__post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/imports': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Create Import
     * @description 创建导入任务（异步复制入库）。
     */
    post: operations['create_import_library_imports_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/imports/{job_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Get Import Job
     * @description 导入进度。
     */
    get: operations['get_import_job_library_imports__job_id__get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * List Resources
     * @description 资源分页列表（可按类型/状态/关键词/标签/分类过滤；默认不含合集成员）。
     *
     *     private=True 只返回隐私库中的资源，且必须处于解锁态。
     */
    get: operations['list_resources_library_resources_get']
    put?: never
    /**
     * Create Resource
     * @description 创建资源（入库）。
     */
    post: operations['create_resource_library_resources_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/batch': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Batch Resources
     * @description 批量 trash / restore / purge / add_tags；逐条处理，失败项返回明细。
     */
    post: operations['batch_resources_library_resources_batch_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/av-metadata/batch': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Parse Av Metadata Batch
     * @description 批量本地识别 AV 番号（不联网）；逐条返回成功 id 与失败原因。
     */
    post: operations['parse_av_metadata_batch_library_resources_av_metadata_batch_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/content': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Get Resource Content
     * @description 流式返回库内 primary 副本（锁定态的隐私资源按不存在处理）。
     */
    get: operations['get_resource_content_library_resources__resource_id__content_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/files/{file_id}/content': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Get Resource File Content
     * @description 流式返回包内指定文件（锁定态的隐私资源按不存在处理）。
     */
    get: operations['get_resource_file_content_library_resources__resource_id__files__file_id__content_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Get Resource
     * @description 资源详情。
     */
    get: operations['get_resource_library_resources__resource_id__get']
    put?: never
    post?: never
    /**
     * Delete Resource
     * @description 软删：移入回收站。
     */
    delete: operations['delete_resource_library_resources__resource_id__delete']
    options?: never
    head?: never
    /**
     * Patch Resource
     * @description 部分更新标题/描述/评分/分类名/标签名。
     */
    patch: operations['patch_resource_library_resources__resource_id__patch']
    trace?: never
  }
  '/library/resources/{resource_id}/cover': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Replace Cover
     * @description 将本机图片复制为包内 cover，不替换 primary。
     */
    post: operations['replace_cover_library_resources__resource_id__cover_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/subtitles': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Subtitles */
    get: operations['list_subtitles_library_resources__resource_id__subtitles_get']
    put?: never
    /**
     * Add Subtitle
     * @description 将本机字幕复制进包内，按原始视频名改名。
     */
    post: operations['add_subtitle_library_resources__resource_id__subtitles_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/av-metadata': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Parse Av Metadata
     * @description 从标题/文件名识别 AV 番号，补齐发行日期与片商（本地兜底）。
     */
    post: operations['parse_av_metadata_library_resources__resource_id__av_metadata_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/restore': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Restore Resource
     * @description 从回收站恢复。
     */
    post: operations['restore_resource_library_resources__resource_id__restore_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/purge': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Purge Resource
     * @description 彻底删除：删库内包并 DROP 行。
     */
    post: operations['purge_resource_library_resources__resource_id__purge_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/seed/demo': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Seed Demo
     * @description 库为空时写入示例素材（200 图片 / 80 视频）；已有内容时不写入、不覆盖。
     */
    post: operations['seed_demo_library_seed_demo_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/progress': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Progress */
    get: operations['get_progress_library_resources__resource_id__progress_get']
    /** Put Progress */
    put: operations['put_progress_library_resources__resource_id__progress_put']
    post?: never
    /** Delete Progress */
    delete: operations['delete_progress_library_resources__resource_id__progress_delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/progress/resume': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Resume */
    get: operations['resume_library_progress_resume_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/import-suggestions': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Suggestions */
    get: operations['list_suggestions_library_import_suggestions_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/import-suggestions/summary': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Suggestions Summary */
    get: operations['suggestions_summary_library_import_suggestions_summary_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/import-suggestions/rules': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Read Rules */
    get: operations['read_rules_library_import_suggestions_rules_get']
    /** Write Rules */
    put: operations['write_rules_library_import_suggestions_rules_put']
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/import-suggestions/settings': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Import Settings */
    get: operations['get_import_settings_library_import_suggestions_settings_get']
    /** Update Import Settings */
    put: operations['update_import_settings_library_import_suggestions_settings_put']
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/import-suggestions/apply': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Apply Suggestions */
    post: operations['apply_suggestions_library_import_suggestions_apply_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/import-suggestions/reject': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Reject Suggestions */
    post: operations['reject_suggestions_library_import_suggestions_reject_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/photos/timeline': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Photo Timeline
     * @description Timeline by scope (image/video/media); per-type include/exclude rules.
     *
     *     传 ``limit`` 时启用 keyset 分页（按拍摄时间倒序，无拍摄时间排最后），
     *     响应带 ``hasMore``/``nextCursor``；不传则保持旧契约一次返回全部。
     *
     *     ``minLat/maxLat/minLng/maxLng`` 四者齐全时只返回 primary 文件坐标落在
     *     视口内的资源（含边界，NULL 坐标排除），可与 ``mapVisible``/``mapOnly``
     *     组合；缺任一参数时忽略视口过滤。
     */
    get: operations['photo_timeline_library_photos_timeline_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/photos/backfill': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Photo Backfill
     * @description 回填拍摄时间/GPS；只补旧图，不覆盖已有值。
     */
    post: operations['photo_backfill_library_photos_backfill_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/photos/backfill-thumbnails': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Photo Thumbnail Backfill
     * @description 补齐缺失缩略图；force=true 时重建已有缩略图。
     */
    post: operations['photo_thumbnail_backfill_library_photos_backfill_thumbnails_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/photos/{resource_id}/thumbnail/rebuild': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Photo Thumbnail Rebuild
     * @description 单张重建缩略图，并为 HEIC/HEIF 生成浏览器预览。
     */
    post: operations['photo_thumbnail_rebuild_library_photos__resource_id__thumbnail_rebuild_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/photos/bursts': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Photo Bursts
     * @description 返回照片库里的连拍组（拍摄时间相邻 ≤2 秒且至少 2 张），按时间倒序。
     *
     *     散图（不足 2 张）不返回；`dateFrom`/`dateTo` 作为隐藏别名兼容前端 camelCase 习惯。
     */
    get: operations['photo_bursts_library_photos_bursts_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/collections': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Collections */
    get: operations['list_collections_library_collections_get']
    put?: never
    /** Create Collection */
    post: operations['create_collection_library_collections_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/collections/{collection_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Collection */
    get: operations['get_collection_library_collections__collection_id__get']
    put?: never
    post?: never
    /** Delete Collection */
    delete: operations['delete_collection_library_collections__collection_id__delete']
    options?: never
    head?: never
    /** Patch Collection */
    patch: operations['patch_collection_library_collections__collection_id__patch']
    trace?: never
  }
  '/library/collections/{collection_id}/items': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Collection Members */
    get: operations['collection_members_library_collections__collection_id__items_get']
    put?: never
    /** Add Collection Item */
    post: operations['add_collection_item_library_collections__collection_id__items_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/collections/{collection_id}/items/batch': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Add Collection Items */
    post: operations['add_collection_items_library_collections__collection_id__items_batch_post']
    /**
     * Remove Collection Items
     * @description 从合集批量移除资源（资源本身保留）。
     */
    delete: operations['remove_collection_items_library_collections__collection_id__items_batch_delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/collections/{collection_id}/items/{resource_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    /** Remove Collection Item */
    delete: operations['remove_collection_item_library_collections__collection_id__items__resource_id__delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/collections/{collection_id}/items/{resource_id}/move': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Move Collection Item */
    post: operations['move_collection_item_library_collections__collection_id__items__resource_id__move_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/collections/{collection_id}/export': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Export Collection
     * @description 把合集全部文件按顺序复制到目标目录（主文件 + 剧集 + 特典）。
     *
     *     同一合集已有导出在跑时返回 409（detail 是结构化 dict：code=export_running）。
     */
    post: operations['export_collection_library_collections__collection_id__export_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/collections/{collection_id}/export/progress': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Collection Export Progress
     * @description 导出进度：total/done/percent/state，前端据此画进度条。
     */
    get: operations['collection_export_progress_library_collections__collection_id__export_progress_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/collections/{collection_id}/export/cancel': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Cancel Collection Export
     * @description 请求取消；没有运行中的导出时返回 409（code=export_not_running）。
     */
    post: operations['cancel_collection_export_library_collections__collection_id__export_cancel_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/collections': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Collections Of Resource
     * @description 某资源所属的合集（信息栏「加入合集」用）。
     */
    get: operations['collections_of_resource_library_resources__resource_id__collections_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/watch-revision': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Watch Revision
     * @description 监视导入修订号与最近类型；无导入时为 {revision: 0, type: null}。
     */
    get: operations['watch_revision_library_watch_revision_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/games/recent-launches': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Game Launches */
    get: operations['game_launches_library_games_recent_launches_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/tree': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Work Directory Tree */
    get: operations['work_directory_tree_library_resources__resource_id__tree_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/work-config': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Work Config */
    get: operations['get_work_config_library_resources__resource_id__work_config_get']
    /** Put Work Config */
    put: operations['put_work_config_library_resources__resource_id__work_config_put']
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/work-directories': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Create Work Directory */
    post: operations['create_work_directory_library_work_directories_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/notes': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Create Note */
    post: operations['create_note_library_resources__resource_id__notes_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/notes/{note_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    /** Remove Note */
    delete: operations['remove_note_library_resources__resource_id__notes__note_id__delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/consumptions': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Create Consumption */
    post: operations['create_consumption_library_consumptions_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/todos': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Create Todo */
    post: operations['create_todo_library_resources__resource_id__todos_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/todos/{todo_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    /** Delete Todo */
    delete: operations['delete_todo_library_resources__resource_id__todos__todo_id__delete']
    options?: never
    head?: never
    /** Patch Todo */
    patch: operations['patch_todo_library_resources__resource_id__todos__todo_id__patch']
    trace?: never
  }
  '/library/categories': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Categories */
    get: operations['list_categories_library_categories_get']
    put?: never
    /** Create Category */
    post: operations['create_category_library_categories_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/categories/{category_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    /** Delete Category */
    delete: operations['delete_category_library_categories__category_id__delete']
    options?: never
    head?: never
    /** Patch Category */
    patch: operations['patch_category_library_categories__category_id__patch']
    trace?: never
  }
  '/library/saved-views': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Saved Views */
    get: operations['list_saved_views_library_saved_views_get']
    put?: never
    /** Create Saved View */
    post: operations['create_saved_view_library_saved_views_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/saved-views/{view_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Saved View */
    get: operations['get_saved_view_library_saved_views__view_id__get']
    put?: never
    post?: never
    /** Delete Saved View */
    delete: operations['delete_saved_view_library_saved_views__view_id__delete']
    options?: never
    head?: never
    /** Patch Saved View */
    patch: operations['patch_saved_view_library_saved_views__view_id__patch']
    trace?: never
  }
  '/library/home': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Home */
    get: operations['home_library_home_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/tags': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Tags */
    get: operations['list_tags_library_tags_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/tags/stats': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Tag Stats */
    get: operations['get_tag_stats_library_tags_stats_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/tags/{tag_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    /** Delete Tag */
    delete: operations['delete_tag_library_tags__tag_id__delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/timeline-notes': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Date Notes */
    get: operations['list_date_notes_library_timeline_notes_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/timeline-notes/date/{date}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Date Note */
    get: operations['get_date_note_library_timeline_notes_date__date__get']
    /** Upsert Date Note */
    put: operations['upsert_date_note_library_timeline_notes_date__date__put']
    post?: never
    /** Delete Date Note */
    delete: operations['delete_date_note_library_timeline_notes_date__date__delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/timeline-notes/saved-view/{saved_view_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Saved View Note */
    get: operations['get_saved_view_note_library_timeline_notes_saved_view__saved_view_id__get']
    /** Upsert Saved View Note */
    put: operations['upsert_saved_view_note_library_timeline_notes_saved_view__saved_view_id__put']
    post?: never
    /** Delete Saved View Note */
    delete: operations['delete_saved_view_note_library_timeline_notes_saved_view__saved_view_id__delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/characters': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Characters */
    get: operations['list_characters_library_characters_get']
    put?: never
    /** Create Character */
    post: operations['create_character_library_characters_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/characters/works': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Works */
    get: operations['list_works_library_characters_works_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/characters/{character_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Character */
    get: operations['get_character_library_characters__character_id__get']
    put?: never
    post?: never
    /** Delete Character */
    delete: operations['delete_character_library_characters__character_id__delete']
    options?: never
    head?: never
    /** Patch Character */
    patch: operations['patch_character_library_characters__character_id__patch']
    trace?: never
  }
  '/library/characters/{character_id}/collections': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Character Collections */
    get: operations['character_collections_library_characters__character_id__collections_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/characters/{character_id}/merge': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Merge Character */
    post: operations['merge_character_library_characters__character_id__merge_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/persons': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Persons */
    get: operations['list_persons_library_persons_get']
    put?: never
    /** Create Person */
    post: operations['create_person_library_persons_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/persons/{person_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Person */
    get: operations['get_person_library_persons__person_id__get']
    put?: never
    post?: never
    /** Delete Person */
    delete: operations['delete_person_library_persons__person_id__delete']
    options?: never
    head?: never
    /** Patch Person */
    patch: operations['patch_person_library_persons__person_id__patch']
    trace?: never
  }
  '/library/persons/{person_id}/characters': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Person Characters */
    get: operations['person_characters_library_persons__person_id__characters_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/persons/{person_id}/credits': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Person Credits
     * @description 扮演者详情：关联的 active 作品，按类型分组并标注角色名。
     */
    get: operations['person_credits_library_persons__person_id__credits_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/persons/{person_id}/merge': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Merge Person */
    post: operations['merge_person_library_persons__person_id__merge_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/persons/{person_id}/profile': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Get Person Profile
     * @description 无资料时返回空字段，而不是 404；person 不存在才 404。
     */
    get: operations['get_person_profile_library_persons__person_id__profile_get']
    /** Save Person Profile */
    put: operations['save_person_profile_library_persons__person_id__profile_put']
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/privacy': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Get Privacy State
     * @description 隐私库状态：是否已设置密码、当前是否解锁、空闲超时分钟数。
     */
    get: operations['get_privacy_state_library_privacy_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/privacy/password': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Set Privacy Password
     * @description 首次设置或修改隐私密码（修改需提供旧密码），成功后立即解锁。
     */
    post: operations['set_privacy_password_library_privacy_password_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/privacy/unlock': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Unlock Privacy
     * @description 校验密码后解锁：隐藏内容重新出现在原库中。
     */
    post: operations['unlock_privacy_library_privacy_unlock_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/privacy/lock': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Lock Privacy
     * @description 立即锁定，隐藏内容从各库中消失。
     */
    post: operations['lock_privacy_library_privacy_lock_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/subtitles/{track_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    /** Detach Subtitle */
    delete: operations['detach_subtitle_library_subtitles__track_id__delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/covers/backfill': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Backfill Covers */
    post: operations['backfill_covers_library_resources__resource_id__covers_backfill_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/episodes/{episode_id}/cover': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    /** Update Episode Cover */
    put: operations['update_episode_cover_library_episodes__episode_id__cover_put']
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/audio/organize': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Organize Existing Audio
     * @description 把旧 audio 资源按文件标签补建到音乐专辑/艺术家（只处理尚无曲目行的）。
     *
     *     旧库里的音频记录在导入时还没读专辑标签，所以不会出现在专辑/艺术家页；调用一次
     *     本接口即可用 ffprobe 重新读取本地文件标签并补建曲目，不联网、不动原文件。
     */
    post: operations['organize_existing_audio_library_audio_organize_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/audio/albums': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * List Audio Albums
     * @description 专辑列表；按发行日期倒序、未知日期最后。
     */
    get: operations['list_audio_albums_library_audio_albums_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/audio/albums/{album_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Audio Album */
    get: operations['get_audio_album_library_audio_albums__album_id__get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/audio/artists': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Audio Artists */
    get: operations['list_audio_artists_library_audio_artists_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/audio/artists/{artist_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Audio Artist */
    get: operations['get_audio_artist_library_audio_artists__artist_id__get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/audio/timeline': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Get Audio Timeline
     * @description 按专辑发行日倒序分页；无发行日单列 unknownAlbums，不伪造日期。
     */
    get: operations['get_audio_timeline_library_audio_timeline_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/audio/tracks/{resource_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    /**
     * Patch Audio Track
     * @description 手工改归属/曲序：albumId 是主键，不接受专辑名匹配。
     */
    patch: operations['patch_audio_track_library_audio_tracks__resource_id__patch']
    trace?: never
  }
  '/library/audio/albums/{album_id}/scrape/search': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Search Audio Album
     * @description 只读检索候选；不写专辑、艺术家或曲目。
     */
    post: operations['search_audio_album_library_audio_albums__album_id__scrape_search_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/audio/albums/{album_id}/scrape/preview': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Preview Audio Album
     * @description 拉取 release 并返回本地曲目映射；仍不写库。
     */
    post: operations['preview_audio_album_library_audio_albums__album_id__scrape_preview_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/audio/albums/{album_id}/scrape/confirm': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Confirm Audio Album
     * @description 必须 confirmed=true 且 revision 匹配才写；默认只补缺，不覆盖已有编辑。
     */
    post: operations['confirm_audio_album_library_audio_albums__album_id__scrape_confirm_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/files/{file_id}/audio-tracks': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Audio Tracks */
    get: operations['audio_tracks_library_resources__resource_id__files__file_id__audio_tracks_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/files/{file_id}/audio/{index}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Audio Stream */
    get: operations['audio_stream_library_resources__resource_id__files__file_id__audio__index__get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/audio/albums/{album_id}/cover/content': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Audio Album Cover */
    get: operations['get_audio_album_cover_library_audio_albums__album_id__cover_content_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/audio/albums/{album_id}/cover': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    /** Put Audio Album Cover */
    put: operations['put_audio_album_cover_library_audio_albums__album_id__cover_put']
    post?: never
    /** Delete Audio Album Cover */
    delete: operations['delete_audio_album_cover_library_audio_albums__album_id__cover_delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/audio/artists/{artist_id}/image/content': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Audio Artist Image */
    get: operations['get_audio_artist_image_library_audio_artists__artist_id__image_content_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/audio/artists/{artist_id}/image': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    /** Put Audio Artist Image */
    put: operations['put_audio_artist_image_library_audio_artists__artist_id__image_put']
    post?: never
    /** Delete Audio Artist Image */
    delete: operations['delete_audio_artist_image_library_audio_artists__artist_id__image_delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/audio/artists/{artist_id}/scrape/search': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Search Audio Artist */
    post: operations['search_audio_artist_library_audio_artists__artist_id__scrape_search_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/audio/artists/{artist_id}/scrape/preview': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Preview Audio Artist */
    post: operations['preview_audio_artist_library_audio_artists__artist_id__scrape_preview_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/audio/artists/{artist_id}/scrape/confirm': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Confirm Audio Artist */
    post: operations['confirm_audio_artist_library_audio_artists__artist_id__scrape_confirm_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/audio/tracks/{resource_id}/scrape/search': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Search Audio Recording */
    post: operations['search_audio_recording_library_audio_tracks__resource_id__scrape_search_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/audio/tracks/{resource_id}/scrape/preview': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Preview Audio Recording */
    post: operations['preview_audio_recording_library_audio_tracks__resource_id__scrape_preview_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/audio/tracks/{resource_id}/scrape/confirm': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Confirm Audio Recording */
    post: operations['confirm_audio_recording_library_audio_tracks__resource_id__scrape_confirm_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/episodes': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Append Episode */
    post: operations['append_episode_library_resources__rid__episodes_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/episodes/{eid}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    /** Remove Episode */
    delete: operations['remove_episode_library_resources__rid__episodes__eid__delete']
    options?: never
    head?: never
    /**
     * Update Episode
     * @description 改季/改集号：同季集号冲突 409，目标季不存在时自动建季。
     */
    patch: operations['update_episode_library_resources__rid__episodes__eid__patch']
    trace?: never
  }
  '/library/resources/{rid}/episodes/{eid}/replace': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Replace Episode File
     * @description 用新视频替换某一集的物理文件，保留集封面并迁移字幕关联与播放进度。
     */
    post: operations['replace_episode_file_library_resources__rid__episodes__eid__replace_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/episodes/batch': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Batch Update Episodes */
    post: operations['batch_update_episodes_library_resources__rid__episodes_batch_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/episodes/rename-files': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Rename Episode Files */
    post: operations['rename_episode_files_library_resources__rid__episodes_rename_files_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/extras': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Append Extra */
    post: operations['append_extra_library_resources__rid__extras_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/extras/{eid}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    /** Remove Extra */
    delete: operations['remove_extra_library_resources__rid__extras__eid__delete']
    options?: never
    head?: never
    /** Update Extra */
    patch: operations['update_extra_library_resources__rid__extras__eid__patch']
    trace?: never
  }
  '/library/resources/{rid}/episodes/to-extra': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Move Episodes To Extras
     * @description 把一集或多集整体转为特典：保留文件与集封面，清除字幕关联与备选版本。
     */
    post: operations['move_episodes_to_extras_library_resources__rid__episodes_to_extra_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/episodes/{eid}/files': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Episode Files */
    get: operations['list_episode_files_library_resources__rid__episodes__eid__files_get']
    put?: never
    /** Add Episode File */
    post: operations['add_episode_file_library_resources__rid__episodes__eid__files_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/episodes/{eid}/files/{fid}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    /** Remove Episode File */
    delete: operations['remove_episode_file_library_resources__rid__episodes__eid__files__fid__delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/episodes/{eid}/files/{fid}/default': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Set Default Episode File */
    post: operations['set_default_episode_file_library_resources__rid__episodes__eid__files__fid__default_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/seasons/merge': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Merge Seasons */
    post: operations['merge_seasons_library_resources__rid__seasons_merge_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/seasons/split': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Split Season */
    post: operations['split_season_library_resources__rid__seasons_split_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/persons/{pid}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    /** Set Person Role */
    patch: operations['set_person_role_library_resources__rid__persons__pid__patch']
    trace?: never
  }
  '/library/authors': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * List Authors
     * @description 按作者 creator 分组，返回作品数与类型数；q 为包含匹配。
     */
    get: operations['list_authors_library_authors_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/authors/{name}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Get Author
     * @description 作者详情：该 creator 的 active 作者作品（authorship 角色组），按类型分组。
     */
    get: operations['get_author_library_authors__name__get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/authors/{name}/profile': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Author Profile */
    get: operations['get_author_profile_library_authors__name__profile_get']
    /** Save Author Profile */
    put: operations['save_author_profile_library_authors__name__profile_put']
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/creators/capabilities': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Creator Capabilities */
    get: operations['get_creator_capabilities_library_creators_capabilities_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/creators': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Creators */
    get: operations['list_creators_library_creators_get']
    put?: never
    /** Create Creator */
    post: operations['create_creator_library_creators_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/creators/{creator_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Creator */
    get: operations['get_creator_library_creators__creator_id__get']
    put?: never
    post?: never
    /** Delete Creator */
    delete: operations['delete_creator_library_creators__creator_id__delete']
    options?: never
    head?: never
    /** Update Creator */
    patch: operations['update_creator_library_creators__creator_id__patch']
    trace?: never
  }
  '/library/creators/{creator_id}/merge': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Merge Creator */
    post: operations['merge_creator_library_creators__creator_id__merge_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/credits': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Resource Credits */
    get: operations['get_resource_credits_library_resources__resource_id__credits_get']
    /** Put Resource Credits */
    put: operations['put_resource_credits_library_resources__resource_id__credits_put']
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/following': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Following
     * @description 返回开始观看且仍有未看集的系列，按最近观看时间倒序。
     */
    get: operations['following_library_following_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/franchises': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Franchises */
    get: operations['list_franchises_library_franchises_get']
    put?: never
    /** Create Franchise */
    post: operations['create_franchise_library_franchises_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/franchises/{franchise_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Franchise */
    get: operations['get_franchise_library_franchises__franchise_id__get']
    put?: never
    post?: never
    /** Delete Franchise */
    delete: operations['delete_franchise_library_franchises__franchise_id__delete']
    options?: never
    head?: never
    /** Update Franchise */
    patch: operations['update_franchise_library_franchises__franchise_id__patch']
    trace?: never
  }
  '/library/franchises/{franchise_id}/items': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Add Franchise Item
     * @description 加成员；重复添加幂等返回已有成员。
     */
    post: operations['add_franchise_item_library_franchises__franchise_id__items_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/franchises/{franchise_id}/items/{resource_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    /** Remove Franchise Item */
    delete: operations['remove_franchise_item_library_franchises__franchise_id__items__resource_id__delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/franchises/{franchise_id}/items/order': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    /** Reorder Franchise Items */
    patch: operations['reorder_franchise_items_library_franchises__franchise_id__items_order_patch']
    trace?: never
  }
  '/library/resources/{resource_id}/lyrics': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Lyrics */
    get: operations['get_lyrics_library_resources__resource_id__lyrics_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/novel': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Novel */
    get: operations['get_novel_library_resources__rid__novel_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/novel/chapters/{index}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    /** Save Chapter */
    put: operations['save_chapter_library_resources__rid__novel_chapters__index__put']
    post?: never
    /** Reset Chapter */
    delete: operations['reset_chapter_library_resources__rid__novel_chapters__index__delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/novel/history': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Novel History */
    get: operations['novel_history_library_resources__rid__novel_history_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/novel-rules': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Rules */
    get: operations['list_rules_library_novel_rules_get']
    put?: never
    /** Create Rule */
    post: operations['create_rule_library_novel_rules_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/novel-rules/{rule_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    /** Delete Rule */
    delete: operations['delete_rule_library_novel_rules__rule_id__delete']
    options?: never
    head?: never
    /** Update Rule */
    patch: operations['update_rule_library_novel_rules__rule_id__patch']
    trace?: never
  }
  '/library/resources/{rid}/novel/preview-rules': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Preview Rules */
    post: operations['preview_rules_library_resources__rid__novel_preview_rules_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/novel/progress': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Progress */
    get: operations['get_progress_library_resources__rid__novel_progress_get']
    /** Save Progress */
    put: operations['save_progress_library_resources__rid__novel_progress_put']
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/game-sessions': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Game Stats */
    get: operations['game_stats_library_resources__rid__game_sessions_get']
    put?: never
    /** Start Game */
    post: operations['start_game_library_resources__rid__game_sessions_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/game-sessions/heartbeat': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Heartbeat */
    post: operations['heartbeat_library_resources__rid__game_sessions_heartbeat_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{rid}/game-sessions/stop': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Stop Game */
    post: operations['stop_game_library_resources__rid__game_sessions_stop_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/game-config': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Game Config */
    get: operations['get_game_config_library_resources__resource_id__game_config_get']
    /** Put Game Config */
    put: operations['put_game_config_library_resources__resource_id__game_config_put']
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/game-config/launch': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Launch Game */
    post: operations['launch_game_library_resources__resource_id__game_config_launch_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/game-saves': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Game Saves */
    get: operations['list_game_saves_library_resources__resource_id__game_saves_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/game-saves/backup': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Backup Game Saves */
    post: operations['backup_game_saves_library_resources__resource_id__game_saves_backup_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/game-saves/backup-jobs': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Start Game Backup Job
     * @description 异步备份任务：立即返回任务快照，线程里流式打包并更新进度（可取消）。
     */
    post: operations['start_game_backup_job_library_resources__resource_id__game_saves_backup_jobs_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/game-backup-jobs': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Game Backup Jobs */
    get: operations['list_game_backup_jobs_library_resources__resource_id__game_backup_jobs_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/game-backup-jobs/{job_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Game Backup Job */
    get: operations['get_game_backup_job_library_resources__resource_id__game_backup_jobs__job_id__get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/game-backup-jobs/{job_id}/cancel': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Cancel Game Backup Job */
    post: operations['cancel_game_backup_job_library_resources__resource_id__game_backup_jobs__job_id__cancel_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/game-config/detect': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Detect Game Config */
    get: operations['detect_game_config_library_resources__resource_id__game_config_detect_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/game-saves/{name}/restore': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Restore Game Save */
    post: operations['restore_game_save_library_resources__resource_id__game_saves__name__restore_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/game-saves/{name}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    /** Delete Game Save */
    delete: operations['delete_game_save_library_resources__resource_id__game_saves__name__delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/library/resources/{resource_id}/game-saves/{name}/restore-jobs': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Start Game Restore Job
     * @description 异步恢复任务：立即返回任务快照；线程里先覆盖前备份，再 staging 事务化替换。
     */
    post: operations['start_game_restore_job_library_resources__resource_id__game_saves__name__restore_jobs_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/tasks': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * List Tasks
     * @description state=all 看全部；active=1 只看排队与运行中。
     */
    get: operations['list_tasks_tasks_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/tasks/{task_id}/cancel': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Cancel Task */
    post: operations['cancel_task_tasks__task_id__cancel_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/tasks/{task_id}/retry': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Retry Task
     * @description Hand retry back to the executor that can safely run the work.
     */
    post: operations['retry_task_tasks__task_id__retry_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/prompts/library/status': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Library Status */
    get: operations['library_status_prompts_library_status_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/prompts/library/export': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Export Library
     * @description 导出内置库，便于安装包不带数据时手动导入。
     */
    get: operations['export_library_prompts_library_export_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/prompts/library/import': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Import Library */
    post: operations['import_library_prompts_library_import_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/prompts/library': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Get Library
     * @description 内置库：分类/标签/角色/预设/模板/规则。前端缓存一次即可。
     */
    get: operations['get_library_prompts_library_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/prompts/saves': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Saves */
    get: operations['list_saves_prompts_saves_get']
    put?: never
    /** Create Save */
    post: operations['create_save_prompts_saves_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/prompts/saves/{save_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Save */
    get: operations['get_save_prompts_saves__save_id__get']
    put?: never
    post?: never
    /** Delete Save */
    delete: operations['delete_save_prompts_saves__save_id__delete']
    options?: never
    head?: never
    /** Patch Save */
    patch: operations['patch_save_prompts_saves__save_id__patch']
    trace?: never
  }
  '/prompts/saves/{save_id}/copy': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Copy Save */
    post: operations['copy_save_prompts_saves__save_id__copy_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/prompts/history': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List History */
    get: operations['list_history_prompts_history_get']
    put?: never
    /** Add History */
    post: operations['add_history_prompts_history_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/prompts/history/{history_id}/pin': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Pin History */
    post: operations['pin_history_prompts_history__history_id__pin_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/prompts/custom/tags': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Custom Tags */
    get: operations['list_custom_tags_prompts_custom_tags_get']
    put?: never
    /** Add Custom Tag */
    post: operations['add_custom_tag_prompts_custom_tags_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/prompts/custom/tags/{item_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    /** Delete Custom Tag */
    delete: operations['delete_custom_tag_prompts_custom_tags__item_id__delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/prompts/custom/presets': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Custom Presets */
    get: operations['list_custom_presets_prompts_custom_presets_get']
    put?: never
    /** Add Custom Preset */
    post: operations['add_custom_preset_prompts_custom_presets_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/prompts/custom/presets/{item_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    /** Delete Custom Preset */
    delete: operations['delete_custom_preset_prompts_custom_presets__item_id__delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/prompts/settings': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Settings */
    get: operations['get_settings_prompts_settings_get']
    /** Put Settings */
    put: operations['put_settings_prompts_settings_put']
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/prompts/export': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /**
     * Export Saves
     * @description 导出全部存档与自定义内容，可直接保存为 JSON 备份。
     */
    get: operations['export_saves_prompts_export_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/prompts/import': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Import Saves
     * @description 导入备份或 PromptForge 的导出 JSON；按正向内容去重。
     */
    post: operations['import_saves_prompts_import_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/assistant/settings': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Assistant Settings */
    get: operations['assistant_settings_ai_assistant_settings_get']
    /** Update Assistant Settings */
    put: operations['update_assistant_settings_ai_assistant_settings_put']
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/assistant/chat': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Assistant Chat */
    post: operations['assistant_chat_ai_assistant_chat_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/assistant/stream': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Assistant Stream */
    post: operations['assistant_stream_ai_assistant_stream_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/assistant/history': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Assistant History */
    get: operations['assistant_history_ai_assistant_history_get']
    put?: never
    post?: never
    /** Delete Assistant History */
    delete: operations['delete_assistant_history_ai_assistant_history_delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/images/{resource_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Inspect Image */
    get: operations['inspect_image_ai_images__resource_id__get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/images/{resource_id}/{capability}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Run Image Action */
    post: operations['run_image_action_ai_images__resource_id___capability__post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/status': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Status */
    get: operations['get_status_ai_status_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/performance': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Performance */
    get: operations['get_performance_ai_performance_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    /** Update Performance */
    patch: operations['update_performance_ai_performance_patch']
    trace?: never
  }
  '/ai/models/install': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Install Model */
    post: operations['install_model_ai_models_install_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/vlm/runtime': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Vlm Runtime */
    get: operations['vlm_runtime_ai_vlm_runtime_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/vlm/runtime/select': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Select Ollama Binary */
    post: operations['select_ollama_binary_ai_vlm_runtime_select_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/vlm/runtime/start': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Start Ollama Runtime */
    post: operations['start_ollama_runtime_ai_vlm_runtime_start_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/anime/install': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Install Anime Tagger */
    post: operations['install_anime_tagger_ai_anime_install_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/vlm/pull': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Pull Vlm */
    post: operations['pull_vlm_ai_vlm_pull_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/vlm/select': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Select Vlm */
    post: operations['select_vlm_ai_vlm_select_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/analyze': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Analyze */
    post: operations['analyze_ai_analyze_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/index': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Build Index */
    post: operations['build_index_ai_index_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/duplicates/scan': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Scan Duplicates */
    post: operations['scan_duplicates_ai_duplicates_scan_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/index/versions': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Index Versions */
    get: operations['get_index_versions_ai_index_versions_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/index/versions/{version_id}/restore': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Restore Index Version */
    post: operations['restore_index_version_ai_index_versions__version_id__restore_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/subtitles/index': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Start Subtitle Index */
    post: operations['start_subtitle_index_ai_subtitles_index_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/subtitles/search': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Search Subtitles */
    get: operations['search_subtitles_ai_subtitles_search_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/suggestions': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Suggestions */
    get: operations['suggestions_ai_suggestions_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/jobs': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Jobs */
    get: operations['list_jobs_ai_jobs_get']
    put?: never
    post?: never
    /** Clear Jobs */
    delete: operations['clear_jobs_ai_jobs_delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/jobs/{job_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Job */
    get: operations['get_job_ai_jobs__job_id__get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/similar': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Similar */
    get: operations['similar_ai_similar_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/search/fusion': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Fusion */
    post: operations['fusion_ai_search_fusion_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/similar/file': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Similar File */
    post: operations['similar_file_ai_similar_file_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/feedback': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Feedback */
    post: operations['feedback_ai_feedback_post']
    /** Remove Feedback */
    delete: operations['remove_feedback_ai_feedback_delete']
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/ai/search': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Search */
    get: operations['search_ai_search_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/scrape/resources/{rid}/undo-text': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Undo Text */
    post: operations['undo_text_scrape_resources__rid__undo_text_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/scrape/health': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Health */
    get: operations['health_scrape_health_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/scrape/jobs': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Create Job */
    post: operations['create_job_scrape_jobs_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/scrape/jobs/{job_id}': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Job */
    get: operations['get_job_scrape_jobs__job_id__get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/scrape/jobs/{job_id}/candidates': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** List Candidates */
    get: operations['list_candidates_scrape_jobs__job_id__candidates_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/scrape/jobs/{job_id}/select': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Select Job Candidate */
    post: operations['select_job_candidate_scrape_jobs__job_id__select_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/scrape/jobs/{job_id}/candidates/{candidate_id}/preview': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Preview Job Candidate */
    get: operations['preview_job_candidate_scrape_jobs__job_id__candidates__candidate_id__preview_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/scrape/proxy-image': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Proxy Image */
    get: operations['proxy_image_scrape_proxy_image_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/scrape/resources/{resource_id}/latest-job': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Latest Job */
    get: operations['latest_job_scrape_resources__resource_id__latest_job_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/settings/': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Settings */
    get: operations['get_settings_settings__get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/settings': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Settings */
    get: operations['get_settings_settings_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/settings/scrape': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    /** Patch Scrape Settings */
    patch: operations['patch_scrape_settings_settings_scrape_patch']
    trace?: never
  }
  '/settings/consume': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    /** Patch Consume Settings */
    patch: operations['patch_consume_settings_settings_consume_patch']
    trace?: never
  }
  '/settings/backup': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Post Backup */
    post: operations['post_backup_settings_backup_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/settings/backup/full': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Post Backup Full */
    post: operations['post_backup_full_settings_backup_full_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/settings/restore/prepare': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Post Restore Prepare */
    post: operations['post_restore_prepare_settings_restore_prepare_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/settings/system': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    /** Pathc Settings */
    patch: operations['pathc_settings_settings_system_patch']
    trace?: never
  }
  '/settings/relocate': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /**
     * Post Relocate
     * @description 迁移数据目录：复制库与资源到空目录并改写路径，重启后生效。
     */
    post: operations['post_relocate_settings_relocate_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/settings/relocate/status': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Get Relocate Status */
    get: operations['get_relocate_status_settings_relocate_status_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/settings/relocate/release': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Post Release Relocation */
    post: operations['post_release_relocation_settings_relocate_release_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/settings/network': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    /** Patch Network Settings */
    patch: operations['patch_network_settings_settings_network_patch']
    trace?: never
  }
  '/settings/export': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Export Settings File */
    get: operations['export_settings_file_settings_export_get']
    put?: never
    /** Export Settings With Credentials */
    post: operations['export_settings_with_credentials_settings_export_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/settings/import': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    /** Import Settings File */
    post: operations['import_settings_file_settings_import_post']
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
  '/settings/watch': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    /** Patch Watch Settings */
    patch: operations['patch_watch_settings_settings_watch_patch']
    trace?: never
  }
  '/settings/parse': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    get?: never
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    /** Patch Parse Settings */
    patch: operations['patch_parse_settings_settings_parse_patch']
    trace?: never
  }
  '/health': {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    /** Health */
    get: operations['health_health_get']
    put?: never
    post?: never
    delete?: never
    options?: never
    head?: never
    patch?: never
    trace?: never
  }
}
export type webhooks = Record<string, never>
export interface components {
  schemas: {
    /** AIAnalyzeRequest */
    AIAnalyzeRequest: {
      /** Resourceids */
      resourceIds?: number[] | null
      /**
       * Onlypending
       * @default true
       */
      onlyPending: boolean
    }
    /** AIDeviceInfo */
    AIDeviceInfo: {
      /** Cpucount */
      cpuCount: number
      /** Memorytotalbytes */
      memoryTotalBytes: number
      /**
       * Memoryavailablebytes
       * @default 0
       */
      memoryAvailableBytes: number
      /**
       * Gpuname
       * @default
       */
      gpuName: string
      /**
       * Vramtotalbytes
       * @default 0
       */
      vramTotalBytes: number
      /**
       * Vramfreebytes
       * @default 0
       */
      vramFreeBytes: number
      /**
       * Platform
       * @default
       */
      platform: string
    }
    /** AIEntitySuggestion */
    AIEntitySuggestion: {
      /** Id */
      id: number
      /** Name */
      name: string
      /** Confidence */
      confidence?: number | null
    }
    /** AIFeedbackRequest */
    AIFeedbackRequest: {
      /** Query */
      query: string
      /** Resourceid */
      resourceId: number
      /** Action */
      action: string
      /**
       * Source
       * @default search
       */
      source: string
      /** Score */
      score?: number | null
      /** Position */
      position?: number | null
      /** Features */
      features?: {
        [key: string]: unknown
      } | null
    }
    /** AIFusionRequest */
    AIFusionRequest: {
      /** Resourceid */
      resourceId: number
      /** Query */
      query: string
      /**
       * Limit
       * @default 30
       */
      limit: number
      /**
       * Strict
       * @default false
       */
      strict: boolean
      /**
       * Imageweight
       * @default 0.5
       */
      imageWeight: number
      /**
       * Textweight
       * @default 0.5
       */
      textWeight: number
    }
    /** AIFusionResponse */
    AIFusionResponse: {
      /** Mode */
      mode: string
      /** Indexed */
      indexed: number
      /** Matched */
      matched: number
      /** Returned */
      returned: number
      /** Items */
      items: components['schemas']['Resource'][]
      /** Scores */
      scores: number[]
      /**
       * Filters
       * @default []
       */
      filters: string[]
    }
    /** AIIndexRequest */
    AIIndexRequest: {
      /**
       * Full
       * @default false
       */
      full: boolean
    }
    /** AIJob */
    AIJob: {
      /** Id */
      id: string
      /** Kind */
      kind: string
      /** Status */
      status: string
      /** Total */
      total: number
      /** Done */
      done: number
      /**
       * Failed
       * @default 0
       */
      failed: number
      /** Percent */
      percent?: number | null
      /** Message */
      message: string
      /** Createdat */
      createdAt: string
      /** Updatedat */
      updatedAt: string
    }
    /** AIMatchExplanation */
    AIMatchExplanation: {
      /** Resourceid */
      resourceId: number
      /**
       * Reasons
       * @default []
       */
      reasons: string[]
      /** Semanticscore */
      semanticScore?: number | null
      /** Duplicatescore */
      duplicateScore?: number | null
      /** Dhashdistance */
      dhashDistance?: number | null
      /**
       * Caption
       * @default
       */
      caption: string
      /**
       * Shortcaption
       * @default
       */
      shortCaption: string
      /**
       * Tags
       * @default []
       */
      tags: string[]
      /**
       * Matchedlabels
       * @default []
       */
      matchedLabels: string[]
      /** Personcount */
      personCount?: number | null
      /** Orientation */
      orientation?: string | null
    }
    /** AIModelInfo */
    AIModelInfo: {
      /** Id */
      id: string
      /** Name */
      name: string
      /** Installed */
      installed: boolean
      /** Dim */
      dim: number
      /** Sizebytes */
      sizeBytes: number
    }
    /** AIPerformance */
    AIPerformance: {
      device: components['schemas']['AIDeviceInfo']
      /**
       * Mode
       * @default balanced
       */
      mode: string
      /**
       * Manual
       * @default 1
       */
      manual: number
      /**
       * Effective
       * @default 1
       */
      effective: number
      /**
       * Safe
       * @default 1
       */
      safe: number
      /**
       * Balanced
       * @default 1
       */
      balanced: number
      /**
       * Max
       * @default 1
       */
      max: number
    }
    /** AIPerformancePatch */
    AIPerformancePatch: {
      /** Mode */
      mode?: string | null
      /** Manual */
      manual?: number | null
    }
    /** AIQueryInsight */
    AIQueryInsight: {
      /** Source */
      source: string
      /**
       * Raw
       * @default
       */
      raw: string
      /**
       * Semantictext
       * @default
       */
      semanticText: string
      /**
       * Strategy
       * @default
       */
      strategy: string
      /**
       * Caption
       * @default
       */
      caption: string
      /**
       * Shortcaption
       * @default
       */
      shortCaption: string
      /**
       * Tags
       * @default []
       */
      tags: string[]
      /**
       * Labels
       * @default []
       */
      labels: string[]
      /**
       * Filters
       * @default []
       */
      filters: string[]
      /** Personcount */
      personCount?: number | null
      /** Orientation */
      orientation?: string | null
      /**
       * Notes
       * @default []
       */
      notes: string[]
    }
    /** AISearchResponse */
    AISearchResponse: {
      /** Items */
      items: components['schemas']['Resource'][]
      /** Scores */
      scores: number[]
      /** Indexed */
      indexed: number
      /** Matched */
      matched: number
      /** Returned */
      returned: number
      /**
       * Filters
       * @default []
       */
      filters: string[]
      queryInsight?: components['schemas']['AIQueryInsight'] | null
      /**
       * Explanations
       * @default []
       */
      explanations: components['schemas']['AIMatchExplanation'][]
      /**
       * Minscore
       * @default 0
       */
      minScore: number
      /**
       * Filteredlowscore
       * @default 0
       */
      filteredLowScore: number
      /**
       * Captionmatched
       * @default 0
       */
      captionMatched: number
      /**
       * Feedbackadjusted
       * @default 0
       */
      feedbackAdjusted: number
      /**
       * Feedback
       * @default {}
       */
      feedback: {
        [key: string]: string
      }
      /**
       * Explored
       * @default false
       */
      explored: boolean
    }
    /** AISimilarFileRequest */
    AISimilarFileRequest: {
      /**
       * Filename
       * @default
       */
      filename: string
      /** Database64 */
      dataBase64: string
      /**
       * Mode
       * @default auto
       */
      mode: string
      /**
       * Limit
       * @default 30
       */
      limit: number
    }
    /** AISimilarResponse */
    AISimilarResponse: {
      /** Mode */
      mode: string
      /** Indexed */
      indexed: number
      /** Returned */
      returned: number
      /** Items */
      items: components['schemas']['Resource'][]
      /** Scores */
      scores: number[]
      /**
       * Duplicates
       * @default []
       */
      duplicates: components['schemas']['Resource'][]
      /**
       * Duplicatescores
       * @default []
       */
      duplicateScores: number[]
      queryInsight?: components['schemas']['AIQueryInsight'] | null
      /**
       * Explanations
       * @default []
       */
      explanations: components['schemas']['AIMatchExplanation'][]
      /**
       * Duplicateexplanations
       * @default []
       */
      duplicateExplanations: components['schemas']['AIMatchExplanation'][]
    }
    /** AIStatus */
    AIStatus: {
      /** Dependencyready */
      dependencyReady: boolean
      model: components['schemas']['AIModelInfo']
      /** Indexed */
      indexed: number
      /** Total */
      total: number
      /**
       * Personcountindexed
       * @default 0
       */
      personCountIndexed: number
      /**
       * Captionready
       * @default false
       */
      captionReady: boolean
      /**
       * Captionmodel
       * @default
       */
      captionModel: string
      /**
       * Captionindexed
       * @default 0
       */
      captionIndexed: number
      /**
       * Vlmruntimeready
       * @default false
       */
      vlmRuntimeReady: boolean
      /**
       * Vlmprovider
       * @default ollama
       */
      vlmProvider: string
      /**
       * Animetaggerready
       * @default false
       */
      animeTaggerReady: boolean
      /**
       * Animetaggersize
       * @default 0
       */
      animeTaggerSize: number
      /**
       * Vlmmodels
       * @default []
       */
      vlmModels: string[]
      /**
       * Vlmmodeldetails
       * @default []
       */
      vlmModelDetails: components['schemas']['AIVLMModelInfo'][]
      /** Indexupdatedat */
      indexUpdatedAt?: string | null
    }
    /** AISuggestionItem */
    AISuggestionItem: {
      /** Resourceid */
      resourceId: number
      /** Title */
      title: string
      /** Thumbnailpath */
      thumbnailPath?: string | null
      /**
       * Tags
       * @default []
       */
      tags: string[]
      /**
       * Newtags
       * @default []
       */
      newTags: components['schemas']['AITagCandidate'][]
      /**
       * Categories
       * @default []
       */
      categories: components['schemas']['AIEntitySuggestion'][]
      /**
       * Characters
       * @default []
       */
      characters: components['schemas']['AIEntitySuggestion'][]
      /**
       * Persons
       * @default []
       */
      persons: components['schemas']['AIEntitySuggestion'][]
      /**
       * Collections
       * @default []
       */
      collections: components['schemas']['AIEntitySuggestion'][]
    }
    /**
     * AITagCandidate
     * @description AI 提议、但不在词表里的标签；`similar_to` 是最近义的用户标签。
     */
    AITagCandidate: {
      /** Name */
      name: string
      /** Similarto */
      similarTo?: string | null
      /** Similarity */
      similarity?: number | null
    }
    /** AIVLMModelInfo */
    AIVLMModelInfo: {
      /** Name */
      name: string
      /**
       * Sizebytes
       * @default 0
       */
      sizeBytes: number
      /**
       * Capabilities
       * @default []
       */
      capabilities: string[]
      /**
       * Supportsvision
       * @default false
       */
      supportsVision: boolean
      /**
       * Selected
       * @default false
       */
      selected: boolean
    }
    /** AIVLMRuntime */
    AIVLMRuntime: {
      /** Running */
      running: boolean
      /** Url */
      url: string
      /**
       * Binarypath
       * @default
       */
      binaryPath: string
      /**
       * Detected
       * @default false
       */
      detected: boolean
      /**
       * Modelsdir
       * @default
       */
      modelsDir: string
      /**
       * Error
       * @default
       */
      error: string
    }
    /** AddVersion */
    AddVersion: {
      /** Fileid */
      fileId: number
      /** Label */
      label?: string | null
    }
    /** AnnotationIn */
    AnnotationIn: {
      /**
       * Chapterindex
       * @default 0
       */
      chapterIndex: number
      /**
       * Paragraphindex
       * @default 0
       */
      paragraphIndex: number
      /**
       * Startoffset
       * @default 0
       */
      startOffset: number
      /**
       * Endoffset
       * @default 0
       */
      endOffset: number
      /** Text */
      text: string
      /**
       * Note
       * @default
       */
      note: string
      /**
       * Color
       * @default yellow
       */
      color: string
    }
    /** AnnotationOut */
    AnnotationOut: {
      /** Id */
      id: number
      /** Chapterindex */
      chapterIndex: number
      /** Paragraphindex */
      paragraphIndex: number
      /** Startoffset */
      startOffset: number
      /** Endoffset */
      endOffset: number
      /** Text */
      text: string
      /** Note */
      note: string
      /** Color */
      color: string
      /** Createdat */
      createdAt: string
    }
    /** AnnotationPatch */
    AnnotationPatch: {
      /** Note */
      note?: string | null
      /** Color */
      color?: string | null
    }
    /** AssistantChatRequest */
    AssistantChatRequest: {
      /** Messages */
      messages: components['schemas']['AssistantMessage'][]
    }
    /** AssistantHistoryClearResult */
    AssistantHistoryClearResult: {
      /**
       * Deleted
       * @default 0
       */
      deleted: number
    }
    /** AssistantHistoryMessage */
    AssistantHistoryMessage: {
      /** Id */
      id: number
      /** Role */
      role: string
      /** Content */
      content: string
      /** Createdat */
      createdAt: string
    }
    /** AssistantMessage */
    AssistantMessage: {
      /** Role */
      role: string
      /** Content */
      content: string
    }
    /** AssistantReply */
    AssistantReply: {
      /** Reply */
      reply: string
      /**
       * Fallback
       * @default false
       */
      fallback: boolean
      /**
       * Provider
       * @default
       */
      provider: string
      /**
       * Model
       * @default
       */
      model: string
    }
    /** AssistantSettings */
    AssistantSettings: {
      /**
       * Provider
       * @default ollama
       */
      provider: string
      /**
       * Baseurl
       * @default
       */
      baseUrl: string
      /**
       * Model
       * @default
       */
      model: string
      /**
       * Apikey
       * @default
       */
      apiKey: string
    }
    /** AssistantSettingsUpdate */
    AssistantSettingsUpdate: {
      /**
       * Provider
       * @default ollama
       */
      provider: string
      /**
       * Baseurl
       * @default
       */
      baseUrl: string
      /**
       * Model
       * @default
       */
      model: string
      /**
       * Apikey
       * @default
       */
      apiKey: string
    }
    /** AudioAlbum */
    AudioAlbum: {
      /** Id */
      id: number
      /** Title */
      title: string
      /** Releasedate */
      releaseDate?: string | null
      /** Mbid */
      mbid?: string | null
      /** Releasegroupmbid */
      releaseGroupMbid?: string | null
      /** Coverpath */
      coverPath?: string | null
      /** Coverurl */
      coverUrl?: string | null
      /**
       * Source
       * @default local
       */
      source: string
      /** Lastscrapedat */
      lastScrapedAt?: string | null
      /**
       * Revision
       * @default 1
       */
      revision: number
      /** Createdat */
      createdAt?: string | null
      /** Updatedat */
      updatedAt?: string | null
      /** Artists */
      artists?: components['schemas']['AudioArtistCredit'][]
      /**
       * Trackcount
       * @default 0
       */
      trackCount: number
      /**
       * Totalduration
       * @default 0
       */
      totalDuration: number
    }
    /** AudioAlbumDetail */
    AudioAlbumDetail: {
      /** Id */
      id: number
      /** Title */
      title: string
      /** Releasedate */
      releaseDate?: string | null
      /** Mbid */
      mbid?: string | null
      /** Releasegroupmbid */
      releaseGroupMbid?: string | null
      /** Coverpath */
      coverPath?: string | null
      /** Coverurl */
      coverUrl?: string | null
      /**
       * Source
       * @default local
       */
      source: string
      /** Lastscrapedat */
      lastScrapedAt?: string | null
      /**
       * Revision
       * @default 1
       */
      revision: number
      /** Createdat */
      createdAt?: string | null
      /** Updatedat */
      updatedAt?: string | null
      /** Artists */
      artists?: components['schemas']['AudioArtistCredit'][]
      /**
       * Trackcount
       * @default 0
       */
      trackCount: number
      /**
       * Totalduration
       * @default 0
       */
      totalDuration: number
      /** Tracks */
      tracks?: components['schemas']['AudioTrack'][]
    }
    /** AudioAlbumPage */
    AudioAlbumPage: {
      /** Items */
      items?: components['schemas']['AudioAlbum'][]
      /**
       * Total
       * @default 0
       */
      total: number
      /**
       * Limit
       * @default 50
       */
      limit: number
      /**
       * Offset
       * @default 0
       */
      offset: number
    }
    /** AudioArtist */
    AudioArtist: {
      /** Id */
      id: number
      /** Name */
      name: string
      /** Sortname */
      sortName?: string | null
      /** Mbid */
      mbid?: string | null
      /** Imagepath */
      imagePath?: string | null
      /** Imageurl */
      imageUrl?: string | null
      /**
       * Albumcount
       * @default 0
       */
      albumCount: number
      /**
       * Trackcount
       * @default 0
       */
      trackCount: number
      /** Createdat */
      createdAt?: string | null
      /** Updatedat */
      updatedAt?: string | null
    }
    /** AudioArtistCredit */
    AudioArtistCredit: {
      /** Id */
      id: number
      /** Name */
      name: string
      /** Credit */
      credit?: string | null
    }
    /** AudioArtistDetail */
    AudioArtistDetail: {
      /** Id */
      id: number
      /** Name */
      name: string
      /** Sortname */
      sortName?: string | null
      /** Mbid */
      mbid?: string | null
      /** Imagepath */
      imagePath?: string | null
      /** Imageurl */
      imageUrl?: string | null
      /**
       * Albumcount
       * @default 0
       */
      albumCount: number
      /**
       * Trackcount
       * @default 0
       */
      trackCount: number
      /** Createdat */
      createdAt?: string | null
      /** Updatedat */
      updatedAt?: string | null
      /** Albums */
      albums?: components['schemas']['AudioAlbum'][]
    }
    /** AudioArtistPage */
    AudioArtistPage: {
      /** Items */
      items?: components['schemas']['AudioArtist'][]
      /**
       * Total
       * @default 0
       */
      total: number
      /**
       * Limit
       * @default 50
       */
      limit: number
      /**
       * Offset
       * @default 0
       */
      offset: number
    }
    /** AudioArtistScrapeCandidate */
    AudioArtistScrapeCandidate: {
      /** Mbid */
      mbid: string
      /** Name */
      name: string
      /** Type */
      type?: string | null
      /** Country */
      country?: string | null
      /** Disambiguation */
      disambiguation?: string | null
      /** Score */
      score?: number | null
    }
    /** AudioArtistScrapeConfirmRequest */
    AudioArtistScrapeConfirmRequest: {
      /** Mbid */
      mbid: string
      /**
       * Confirmed
       * @constant
       */
      confirmed: true
      /**
       * Overwrite
       * @default false
       */
      overwrite: boolean
    }
    /** AudioArtistScrapeDetail */
    AudioArtistScrapeDetail: {
      /** Mbid */
      mbid: string
      /** Name */
      name: string
      /** Sortname */
      sortName?: string | null
      /** Type */
      type?: string | null
      /** Country */
      country?: string | null
      /** Disambiguation */
      disambiguation?: string | null
      /** Aliases */
      aliases?: string[]
    }
    /** AudioArtistScrapePreview */
    AudioArtistScrapePreview: {
      artist: components['schemas']['AudioArtistDetail']
      candidate: components['schemas']['AudioArtistScrapeDetail']
    }
    /** AudioArtistScrapeSearchResult */
    AudioArtistScrapeSearchResult: {
      /** Items */
      items?: components['schemas']['AudioArtistScrapeCandidate'][]
    }
    /** AudioImageSetRequest */
    AudioImageSetRequest: {
      /** Path */
      path: string
    }
    /**
     * AudioOrganizeResult
     * @description 把已有 audio 资源按本地标签补建到音乐专辑/艺术家（仅处理尚无曲目行的资源）。
     */
    AudioOrganizeResult: {
      /**
       * Scanned
       * @default 0
       */
      scanned: number
      /**
       * Organized
       * @default 0
       */
      organized: number
      /**
       * Skipped
       * @default 0
       */
      skipped: number
    }
    /** AudioRecordingRelease */
    AudioRecordingRelease: {
      /** Mbid */
      mbid?: string | null
      /** Title */
      title: string
      /** Releasedate */
      releaseDate?: string | null
    }
    /** AudioRecordingScrapeCandidate */
    AudioRecordingScrapeCandidate: {
      /** Mbid */
      mbid: string
      /** Title */
      title: string
      /**
       * Artistcredit
       * @default
       */
      artistCredit: string
      /** Releasetitle */
      releaseTitle?: string | null
      /** Releasedate */
      releaseDate?: string | null
      /** Score */
      score?: number | null
    }
    /** AudioRecordingScrapeConfirmRequest */
    AudioRecordingScrapeConfirmRequest: {
      /** Mbid */
      mbid: string
      /**
       * Confirmed
       * @constant
       */
      confirmed: true
      /**
       * Overwrite
       * @default false
       */
      overwrite: boolean
    }
    /** AudioRecordingScrapeDetail */
    AudioRecordingScrapeDetail: {
      /** Mbid */
      mbid: string
      /** Title */
      title: string
      /**
       * Artistcredit
       * @default
       */
      artistCredit: string
      /** Artists */
      artists?: components['schemas']['AudioScrapeArtist'][]
      /** Releases */
      releases?: components['schemas']['AudioRecordingRelease'][]
      /** Discnumber */
      discNumber?: number | null
      /** Tracknumber */
      trackNumber?: number | null
    }
    /** AudioRecordingScrapePreview */
    AudioRecordingScrapePreview: {
      track: components['schemas']['AudioTrack']
      candidate: components['schemas']['AudioRecordingScrapeDetail']
    }
    /** AudioRecordingScrapeSearchResult */
    AudioRecordingScrapeSearchResult: {
      /** Items */
      items?: components['schemas']['AudioRecordingScrapeCandidate'][]
    }
    /** AudioScrapeArtist */
    AudioScrapeArtist: {
      /** Mbid */
      mbid?: string | null
      /** Name */
      name: string
      /** Sortname */
      sortName?: string | null
      /** Credit */
      credit?: string | null
    }
    /** AudioScrapeCandidate */
    AudioScrapeCandidate: {
      /** Mbid */
      mbid: string
      /** Title */
      title: string
      /**
       * Artistcredit
       * @default
       */
      artistCredit: string
      /** Releasedate */
      releaseDate?: string | null
      /** Releasegroupmbid */
      releaseGroupMbid?: string | null
      /** Score */
      score?: number | null
    }
    /** AudioScrapeConfirmRequest */
    AudioScrapeConfirmRequest: {
      /** Mbid */
      mbid: string
      /** Expectedrevision */
      expectedRevision: number
      /**
       * Confirmed
       * @constant
       */
      confirmed: true
      /**
       * Overwrite
       * @default false
       */
      overwrite: boolean
    }
    /** AudioScrapePreview */
    AudioScrapePreview: {
      album: components['schemas']['AudioAlbumDetail']
      release: components['schemas']['AudioScrapeRelease']
      /** Mappings */
      mappings?: components['schemas']['AudioScrapeTrackMapping'][]
      /** Expectedrevision */
      expectedRevision: number
    }
    /** AudioScrapePreviewRequest */
    AudioScrapePreviewRequest: {
      /** Mbid */
      mbid: string
    }
    /** AudioScrapeRelease */
    AudioScrapeRelease: {
      /** Mbid */
      mbid: string
      /** Title */
      title: string
      /** Releasedate */
      releaseDate?: string | null
      /** Releasegroupmbid */
      releaseGroupMbid?: string | null
      /**
       * Artistcredit
       * @default
       */
      artistCredit: string
      /** Artists */
      artists?: components['schemas']['AudioScrapeArtist'][]
      /** Tracks */
      tracks?: components['schemas']['AudioScrapeReleaseTrack'][]
    }
    /** AudioScrapeReleaseTrack */
    AudioScrapeReleaseTrack: {
      /** Title */
      title: string
      /** Discnumber */
      discNumber?: number | null
      /** Tracknumber */
      trackNumber?: number | null
      /** Recordingmbid */
      recordingMbid?: string | null
      /** Artists */
      artists?: components['schemas']['AudioScrapeArtist'][]
    }
    /** AudioScrapeSearchRequest */
    AudioScrapeSearchRequest: {
      /** Query */
      query?: string | null
    }
    /** AudioScrapeSearchResult */
    AudioScrapeSearchResult: {
      /** Items */
      items?: components['schemas']['AudioScrapeCandidate'][]
    }
    /**
     * AudioScrapeTrackMapping
     * @description 本地 resource 到候选 tracks 下标；未唯一匹配时不写入该曲。
     */
    AudioScrapeTrackMapping: {
      /** Resourceid */
      resourceId: number
      /**
       * Matched
       * @default false
       */
      matched: boolean
      /** Matchby */
      matchBy?: ('disc_track' | 'title') | null
      /** Candidateindex */
      candidateIndex?: number | null
    }
    /** AudioTimeline */
    AudioTimeline: {
      /** Days */
      days?: components['schemas']['AudioTimelineDay'][]
      /**
       * Unknowncount
       * @default 0
       */
      unknownCount: number
      /** Unknownalbums */
      unknownAlbums?: components['schemas']['AudioAlbum'][]
      /**
       * Total
       * @default 0
       */
      total: number
      /**
       * Hasmore
       * @default false
       */
      hasMore: boolean
      /** Nextcursor */
      nextCursor?: string | null
    }
    /** AudioTimelineDay */
    AudioTimelineDay: {
      /** Date */
      date: string
      /** Count */
      count: number
      /** Albums */
      albums?: components['schemas']['AudioAlbum'][]
    }
    /**
     * AudioTrack
     * @description 专辑内曲目。title 是归一声明标题，resource_title 是用户资源行标题。
     */
    AudioTrack: {
      /** Resourceid */
      resourceId: number
      /** Albumid */
      albumId?: number | null
      /** Title */
      title: string
      /** Resourcetitle */
      resourceTitle: string
      /** Discnumber */
      discNumber?: number | null
      /** Tracknumber */
      trackNumber?: number | null
      /** Recordingmbid */
      recordingMbid?: string | null
      /** Duration */
      duration?: number | null
      /** Format */
      format?: string | null
      /** Artists */
      artists?: components['schemas']['AudioArtistCredit'][]
    }
    /** AudioTrackItem */
    AudioTrackItem: {
      /** Index */
      index: number
      /** Label */
      label: string
      /** Language */
      language?: string | null
      /** Codec */
      codec?: string | null
      /** Channels */
      channels?: number | null
      /** Url */
      url: string
    }
    /**
     * AudioTrackPatch
     * @description 仅修改音频归属/曲序；albumId 必须给已有专辑主键，不按名称猜。
     */
    AudioTrackPatch: {
      /** Albumid */
      albumId?: number | null
      /** Discnumber */
      discNumber?: number | null
      /** Tracknumber */
      trackNumber?: number | null
    }
    /** AudioTrackPatchResult */
    AudioTrackPatchResult: {
      /** Resourceid */
      resourceId: number
      /** Albumid */
      albumId?: number | null
      /** Discnumber */
      discNumber?: number | null
      /** Tracknumber */
      trackNumber?: number | null
    }
    /** AuthorProfileUpdate */
    AuthorProfileUpdate: {
      /**
       * Bio
       * @default
       */
      bio: string
      /**
       * Avatar Url
       * @default
       */
      avatar_url: string
      /** Links */
      links?: string[]
    }
    /**
     * AvMetadataBatchRequest
     * @description 批量本地识别 AV 番号：ids 去重后逐条处理（上限 200，与通用批量一致）。
     */
    AvMetadataBatchRequest: {
      /** Ids */
      ids: number[]
    }
    /** BackfillResult */
    BackfillResult: {
      /**
       * Generated
       * @default 0
       */
      generated: number
      /**
       * Skipped
       * @default 0
       */
      skipped: number
      /**
       * Failed
       * @default 0
       */
      failed: number
    }
    /** BatchSlot */
    BatchSlot: {
      /** Id */
      id: number
      /** Season */
      season: number
      /** Episode */
      episode: number
    }
    /** BatchUpdate */
    BatchUpdate: {
      /** Items */
      items: components['schemas']['BatchSlot'][]
    }
    /** Bookmark */
    Bookmark: {
      /** Title */
      title: string
      /**
       * Url
       * Format: uri
       */
      url: string
      /**
       * Folder
       * @default
       */
      folder: string
      /** Id */
      id: number
    }
    /** BookmarkDeleteResult */
    BookmarkDeleteResult: {
      /** Removed */
      removed: number
    }
    /** BookmarkFolderCreate */
    BookmarkFolderCreate: {
      /** Path */
      path: string
    }
    /** BookmarkFolderMove */
    BookmarkFolderMove: {
      /** Path */
      path: string
      /**
       * Parentpath
       * @default
       */
      parentPath: string
    }
    /** BookmarkFolderOut */
    BookmarkFolderOut: {
      /** Path */
      path: string
      /** Name */
      name: string
      /** Parentpath */
      parentPath: string
      /** Position */
      position: number
      /** Count */
      count: number
    }
    /** BookmarkFolderPath */
    BookmarkFolderPath: {
      /** Path */
      path: string
    }
    /** BookmarkFolderRename */
    BookmarkFolderRename: {
      /** Path */
      path: string
      /** Newname */
      newName: string
    }
    /** BookmarkFolderResult */
    BookmarkFolderResult: {
      /** Affected */
      affected: number
    }
    /** BookmarkIds */
    BookmarkIds: {
      /** Ids */
      ids: number[]
    }
    /** BookmarkImportResult */
    BookmarkImportResult: {
      /** Added */
      added: number
      /** Skipped */
      skipped: number
    }
    /** BookmarkInput */
    BookmarkInput: {
      /** Title */
      title: string
      /**
       * Url
       * Format: uri
       */
      url: string
      /**
       * Folder
       * @default
       */
      folder: string
    }
    /** BookmarkMove */
    BookmarkMove: {
      /** Ids */
      ids: number[]
      /**
       * Folder
       * @default
       */
      folder: string
    }
    /** BookmarkMoveResult */
    BookmarkMoveResult: {
      /** Moved */
      moved: number
    }
    /** BrowserBookmarkImport */
    BrowserBookmarkImport: {
      /** Sourceid */
      sourceId: string
    }
    /** BrowserBookmarkSource */
    BrowserBookmarkSource: {
      /** Id */
      id: string
      /** Browser */
      browser: string
      /** Profile */
      profile: string
      /** Count */
      count: number
    }
    /**
     * Category
     * @description 分类词表；每个资源类型一棵独立树。
     */
    Category: {
      /** Id */
      id?: number | null
      /** Name */
      name: string
      type?: components['schemas']['ResourceType'] | null
      /** Parentid */
      parentId?: number | null
      /**
       * Sort
       * @default 0
       */
      sort: number
      /**
       * Issystem
       * @default false
       */
      isSystem: boolean
      /**
       * Private
       * @default false
       */
      private: boolean
    }
    /** CategoryCreate */
    CategoryCreate: {
      type: components['schemas']['ResourceType']
      /** Parentid */
      parentId?: number | null
      /** Name */
      name: string
      /**
       * Sort
       * @default 0
       */
      sort: number
      /**
       * Private
       * @default false
       */
      private: boolean
    }
    /**
     * CategoryList
     * @description 分类树（含计数）。
     */
    CategoryList: {
      /** Items */
      items: components['schemas']['CategoryNode'][]
    }
    /** CategoryNode */
    CategoryNode: {
      /** Id */
      id: number
      type: components['schemas']['ResourceType']
      /** Parentid */
      parentId?: number | null
      /** Name */
      name: string
      /**
       * Sort
       * @default 0
       */
      sort: number
      /**
       * Issystem
       * @default false
       */
      isSystem: boolean
      /**
       * Private
       * @default false
       */
      private: boolean
      /**
       * Count
       * @default 0
       */
      count: number
      /** Children */
      children?: components['schemas']['CategoryNode'][]
    }
    /** CategoryPatch */
    CategoryPatch: {
      /** Name */
      name?: string | null
      /** Parentid */
      parentId?: number | null
      /** Sort */
      sort?: number | null
      /** Private */
      private?: boolean | null
    }
    /** CategoryRule */
    CategoryRule: {
      /** Include */
      include?: number[]
      /** Exclude */
      exclude?: number[]
    }
    /** ChannelSetting */
    ChannelSetting: {
      /** Mode */
      mode: string
      /**
       * Command
       * @default
       */
      command: string
    }
    /** Character */
    Character: {
      /** Id */
      id?: number | null
      /** Name */
      name: string
      /** Workid */
      workId?: number | null
      /** Workname */
      workName?: string | null
      /** Description */
      description?: string | null
      /** Coverresourceid */
      coverResourceId?: number | null
      /** Coverpath */
      coverPath?: string | null
      /** Aliases */
      aliases?: string[]
      /**
       * Resourcecount
       * @default 0
       */
      resourceCount: number
      /** Createdat */
      createdAt?: string | null
      /** Updatedat */
      updatedAt?: string | null
    }
    /** CharacterBrief */
    CharacterBrief: {
      /** Id */
      id: number
      /** Name */
      name: string
      /** Workid */
      workId?: number | null
      /** Workname */
      workName?: string | null
    }
    /** CharacterCreate */
    CharacterCreate: {
      /** Name */
      name: string
      /** Workname */
      workName?: string | null
      /** Description */
      description?: string | null
      /** Coverresourceid */
      coverResourceId?: number | null
      /** Aliases */
      aliases?: string[]
    }
    /** CharacterList */
    CharacterList: {
      /** Items */
      items?: components['schemas']['Character'][]
    }
    /** CharacterMergeRequest */
    CharacterMergeRequest: {
      /** Sourceid */
      sourceId: number
    }
    /** CharacterPatch */
    CharacterPatch: {
      /** Name */
      name?: string | null
      /** Workname */
      workName?: string | null
      /** Description */
      description?: string | null
      /** Coverresourceid */
      coverResourceId?: number | null
      /** Aliases */
      aliases?: string[] | null
    }
    /**
     * Collection
     * @description 合集：用户手动把资源组成一组（可跨类型、可排序）。
     */
    Collection: {
      /** Id */
      id?: number | null
      /** Title */
      title: string
      /** Description */
      description?: string | null
      /** Rule */
      rule?: {
        [key: string]: unknown
      } | null
      /**
       * Membercount
       * @default 0
       */
      memberCount: number
      /** Previewthumbnails */
      previewThumbnails?: string[]
      /** Createdat */
      createdAt?: string | null
      /** Updatedat */
      updatedAt?: string | null
    }
    /** CollectionAddItem */
    CollectionAddItem: {
      /** Resourceid */
      resourceId: number
    }
    /**
     * CollectionAddItems
     * @description 批量加入合集；忽略重复成员。
     */
    CollectionAddItems: {
      /** Resourceids */
      resourceIds: number[]
    }
    /** CollectionAddItemsResult */
    CollectionAddItemsResult: {
      /** Added */
      added: number
      /** Skipped */
      skipped: number
      /** Missing */
      missing: number
    }
    /**
     * CollectionCard
     * @description 全库混排的合集卡。
     */
    CollectionCard: {
      /**
       * Cardtype
       * @default collection
       * @constant
       */
      cardType: 'collection'
      /** Id */
      id: number
      /** Title */
      title: string
      /**
       * Membercount
       * @default 0
       */
      memberCount: number
      /** Updatedat */
      updatedAt?: string | null
      /** Previewthumbnails */
      previewThumbnails?: string[]
    }
    /** CollectionCreate */
    CollectionCreate: {
      /** Title */
      title: string
      /** Description */
      description?: string | null
      rule?: components['schemas']['CollectionRule'] | null
    }
    /**
     * CollectionExportProgress
     * @description 导出进度：running/cancelled 时前端据此画进度条与取消按钮。
     */
    CollectionExportProgress: {
      /** Collectionid */
      collectionId: number
      /** State */
      state: string
      /** Total */
      total: number
      /** Done */
      done: number
      /** Percent */
      percent: number
      /** Running */
      running: boolean
      /** Targetdir */
      targetDir: string
      /** Error */
      error?: string | null
    }
    /** CollectionExportRequest */
    CollectionExportRequest: {
      /** Targetdir */
      targetDir: string
    }
    /** CollectionExportResult */
    CollectionExportResult: {
      /** Exported */
      exported: number
      /** Skipped */
      skipped: number
      /** Targetdir */
      targetDir: string
      /**
       * Total
       * @default 0
       */
      total: number
      /**
       * Existing
       * @default 0
       */
      existing: number
      /**
       * Overwritten
       * @default 0
       */
      overwritten: number
      /**
       * Failed
       * @default 0
       */
      failed: number
      /**
       * Cleaned
       * @default 0
       */
      cleaned: number
      /**
       * Cancelled
       * @default false
       */
      cancelled: boolean
    }
    /** CollectionList */
    CollectionList: {
      /** Items */
      items: components['schemas']['CollectionOut'][]
    }
    /** CollectionMove */
    CollectionMove: {
      /**
       * Direction
       * @enum {string}
       */
      direction: 'up' | 'down'
    }
    /** CollectionOut */
    CollectionOut: {
      /** Id */
      id: number
      /** Title */
      title: string
      /** Description */
      description?: string | null
      rule?: components['schemas']['CollectionRule'] | null
      /**
       * Membercount
       * @default 0
       */
      memberCount: number
      /** Previewthumbnails */
      previewThumbnails?: string[]
      /** Createdat */
      createdAt?: string | null
      /** Updatedat */
      updatedAt?: string | null
    }
    /** CollectionPatch */
    CollectionPatch: {
      /** Title */
      title?: string | null
      /** Description */
      description?: string | null
    }
    /** CollectionRemoveItemsResult */
    CollectionRemoveItemsResult: {
      /** Removed */
      removed: number
    }
    /**
     * CollectionRule
     * @description 智能合集的保存查询；空规则表示普通手动合集。
     */
    CollectionRule: {
      /** Q */
      q?: string | null
      type?: components['schemas']['ResourceType'] | null
      /** Tagids */
      tagIds?: number[]
      /** Categoryids */
      categoryIds?: number[]
      /**
       * Sort
       * @default createdAt
       * @enum {string}
       */
      sort: 'createdAt' | 'title' | 'updatedAt'
    }
    /** ComicAutoSplitIn */
    ComicAutoSplitIn: {
      /** Chunksize */
      chunkSize?: number | null
    }
    /** ComicAutoSplitOut */
    ComicAutoSplitOut: {
      /** Mode */
      mode: string
      /** Reason */
      reason?: string | null
      /**
       * Detected
       * @default 0
       */
      detected: number
      /**
       * Created
       * @default 0
       */
      created: number
      /**
       * Skipped
       * @default 0
       */
      skipped: number
      /**
       * Pages
       * @default 0
       */
      pages: number
      /** Chapters */
      chapters?: components['schemas']['ComicChapterOut'][]
      /** Volumecovers */
      volumeCovers?: components['schemas']['ComicVolumeCoverOut'][]
    }
    /** ComicBookmarkIn */
    ComicBookmarkIn: {
      /** Page */
      page: number
      /** Note */
      note?: string | null
    }
    /** ComicBookmarkOut */
    ComicBookmarkOut: {
      /** Id */
      id: number
      /** Page */
      page: number
      /** Note */
      note?: string | null
      /** Createdat */
      createdAt?: string | null
    }
    /** ComicBookmarkPatchIn */
    ComicBookmarkPatchIn: {
      /** Note */
      note: string | null
    }
    /** ComicChapterIn */
    ComicChapterIn: {
      /** Title */
      title: string
      /** Startpage */
      startPage: number
      /** Endpage */
      endPage: number
      /** Volume */
      volume?: number | null
    }
    /** ComicChapterOut */
    ComicChapterOut: {
      /** Id */
      id: number
      /** Title */
      title: string
      /** Startpage */
      startPage: number
      /** Endpage */
      endPage: number
      /** Volume */
      volume?: number | null
    }
    /** ComicProgressIn */
    ComicProgressIn: {
      /** Page */
      page: number
    }
    /** ComicVolumeCoverIn */
    ComicVolumeCoverIn: {
      /** Page */
      page: number
    }
    /** ComicVolumeCoverOut */
    ComicVolumeCoverOut: {
      /** Volume */
      volume: number
      /** Page */
      page: number
      /** Fileid */
      fileId: number
      /** Explicit */
      explicit: boolean
    }
    /** ConsumeSettingsPatch */
    ConsumeSettingsPatch: {
      /** Channels */
      channels: {
        [key: string]: components['schemas']['ChannelSetting']
      }
    }
    /** ConsumptionCreate */
    ConsumptionCreate: {
      /** Resourceid */
      resourceId: number
      /**
       * Action
       * @default open
       */
      action: string
    }
    /**
     * ConsumptionItem
     * @description 最近消费/打开记录。
     */
    ConsumptionItem: {
      /** Id */
      id: number
      /** Resourceid */
      resourceId: number
      /** Title */
      title: string
      /** Type */
      type: string
      /** Action */
      action: string
      /** Thumbnailpath */
      thumbnailPath?: string | null
      /** Duration */
      duration?: number | null
      /** Format */
      format?: string | null
      /** Createdat */
      createdAt?: string | null
    }
    /**
     * CoverReplace
     * @description 更换封面：本机已存在的图片路径。
     */
    CoverReplace: {
      /** Path */
      path: string
    }
    /** CreatorCapabilitiesOut */
    CreatorCapabilitiesOut: {
      /** Groups */
      groups?: components['schemas']['CreditRoleGroupOut'][]
      /** Roles */
      roles?: components['schemas']['CreditRoleOut'][]
      /** Types */
      types?: components['schemas']['TypeCreditCapabilityOut'][]
    }
    /** CreatorCreate */
    CreatorCreate: {
      /** Name */
      name: string
      /**
       * Kind
       * @default person
       * @enum {string}
       */
      kind: 'person' | 'organization' | 'other'
      /** Sortname */
      sortName?: string | null
      /** Mbid */
      mbid?: string | null
      /**
       * Bio
       * @default
       */
      bio: string
      /**
       * Avatarurl
       * @default
       */
      avatarUrl: string
      /** Links */
      links?: string[]
      /**
       * Source
       * @default manual
       */
      source: string
    }
    /** CreatorCreditGroup */
    CreatorCreditGroup: {
      /** Type */
      type: string
      /** Items */
      items?: components['schemas']['CreatorCreditItem'][]
    }
    /** CreatorCreditItem */
    CreatorCreditItem: {
      /** Id */
      id: number
      /** Title */
      title: string
      /** Type */
      type: string
      /** Role */
      role: string
      /** Credit */
      credit?: string | null
      /**
       * Position
       * @default 0
       */
      position: number
    }
    /** CreatorDetail */
    CreatorDetail: {
      /** Id */
      id: number
      /**
       * Kind
       * @default person
       */
      kind: string
      /** Name */
      name: string
      /** Sortname */
      sortName?: string | null
      /** Mbid */
      mbid?: string | null
      /**
       * Bio
       * @default
       */
      bio: string
      /**
       * Avatarurl
       * @default
       */
      avatarUrl: string
      /** Links */
      links?: string[]
      /**
       * Source
       * @default manual
       */
      source: string
      /** Roles */
      roles?: string[]
      /** Rolegroups */
      roleGroups?: string[]
      /** Rolecounts */
      roleCounts?: components['schemas']['CreatorRoleCount'][]
      /**
       * Resourcecount
       * @default 0
       */
      resourceCount: number
      /**
       * Typecount
       * @default 0
       */
      typeCount: number
      /** Createdat */
      createdAt?: string | null
      /** Updatedat */
      updatedAt?: string | null
      /** Groups */
      groups?: components['schemas']['CreatorCreditGroup'][]
      /** Resources */
      resources?: components['schemas']['CreatorCreditItem'][]
    }
    /** CreatorList */
    CreatorList: {
      /** Items */
      items?: components['schemas']['CreatorSummary'][]
      /**
       * Total
       * @default 0
       */
      total: number
      /**
       * Limit
       * @default 50
       */
      limit: number
      /**
       * Offset
       * @default 0
       */
      offset: number
    }
    /** CreatorMergeRequest */
    CreatorMergeRequest: {
      /** Sourceid */
      sourceId: number
    }
    /** CreatorRoleCount */
    CreatorRoleCount: {
      /** Role */
      role: string
      /** Group */
      group?: string | null
      /**
       * Count
       * @default 0
       */
      count: number
    }
    /** CreatorSummary */
    CreatorSummary: {
      /** Id */
      id: number
      /**
       * Kind
       * @default person
       */
      kind: string
      /** Name */
      name: string
      /** Sortname */
      sortName?: string | null
      /** Mbid */
      mbid?: string | null
      /**
       * Bio
       * @default
       */
      bio: string
      /**
       * Avatarurl
       * @default
       */
      avatarUrl: string
      /** Links */
      links?: string[]
      /**
       * Source
       * @default manual
       */
      source: string
      /** Roles */
      roles?: string[]
      /** Rolegroups */
      roleGroups?: string[]
      /** Rolecounts */
      roleCounts?: components['schemas']['CreatorRoleCount'][]
      /**
       * Resourcecount
       * @default 0
       */
      resourceCount: number
      /**
       * Typecount
       * @default 0
       */
      typeCount: number
      /** Createdat */
      createdAt?: string | null
      /** Updatedat */
      updatedAt?: string | null
    }
    /** CreatorUpdate */
    CreatorUpdate: {
      /** Name */
      name?: string | null
      /** Kind */
      kind?: ('person' | 'organization' | 'other') | null
      /** Sortname */
      sortName?: string | null
      /** Mbid */
      mbid?: string | null
      /** Bio */
      bio?: string | null
      /** Avatarurl */
      avatarUrl?: string | null
      /** Links */
      links?: string[] | null
    }
    /** CreditRoleGroupOut */
    CreditRoleGroupOut: {
      /** Key */
      key: string
      /** Label */
      label: string
      /** Roles */
      roles?: string[]
    }
    /** CreditRoleOut */
    CreditRoleOut: {
      /** Key */
      key: string
      /** Label */
      label: string
      /** Group */
      group: string
    }
    /** CustomPresetIn */
    CustomPresetIn: {
      /** Name */
      name: string
      /** Category */
      category?: string | null
      /**
       * Tags
       * @default
       */
      tags: string
    }
    /** CustomTagIn */
    CustomTagIn: {
      /** En */
      en: string
      /** Zh */
      zh?: string | null
      /**
       * Category
       * @default 其他
       */
      category: string
    }
    /** DuplicateTitleGroup */
    DuplicateTitleGroup: {
      /** Type */
      type: string
      /** Key */
      key: string
      /** Count */
      count: number
      /** Titles */
      titles: string[]
    }
    /**
     * EncryptedSecrets
     * @description 导出文件里的加密凭证信封：口令经 PBKDF2 派生密钥，Fernet 加密载荷。
     */
    EncryptedSecrets: {
      /**
       * Format
       * @default fernet-pbkdf2-sha256
       * @constant
       */
      format: 'fernet-pbkdf2-sha256'
      /**
       * Version
       * @default 1
       * @constant
       */
      version: 1
      /**
       * Iterations
       * @default 390000
       */
      iterations: number
      /** Salt */
      salt: string
      /** Token */
      token: string
    }
    /**
     * EpisodeCoverUpdate
     * @description 手动换封面：给图片路径，或 clear=true 回退作品封面。
     */
    EpisodeCoverUpdate: {
      /** Image Path */
      image_path?: string | null
      /**
       * Clear
       * @default false
       */
      clear: boolean
    }
    /** EpisodeFileVersion */
    EpisodeFileVersion: {
      /** Fileid */
      fileId: number
      /** Name */
      name: string
      /** Path */
      path: string
      /** Size */
      size?: number | null
      /** Format */
      format?: string | null
      /** Label */
      label?: string | null
      /**
       * Isdefault
       * @default false
       */
      isDefault: boolean
      /** Url */
      url?: string | null
    }
    /**
     * EpisodeUpdate
     * @description 改季/改集号；缺省字段保持原值。
     */
    EpisodeUpdate: {
      /** Season */
      season?: number | null
      /** Episode */
      episode?: number | null
      /** Subtitlegroup */
      subtitleGroup?: string | null
    }
    /** ExtraIds */
    ExtraIds: {
      /** Ids */
      ids: number[]
    }
    /** ExtraUpdate */
    ExtraUpdate: {
      /** Title */
      title?: string | null
      /** Sortindex */
      sortIndex?: number | null
      /** Coverfileid */
      coverFileId?: number | null
    }
    /** FileAssignment */
    FileAssignment: {
      /** File */
      file: string
      /**
       * Kind
       * @enum {string}
       */
      kind: 'episode' | 'extra' | 'exclude'
      /** Season */
      season?: number | null
      /** Episode */
      episode?: number | null
    }
    /**
     * Franchise
     * @description 通用系列：用户手动把作品组成一个系列（跨类型、可排序，与番剧季/集无关）。
     */
    Franchise: {
      /** Id */
      id?: number | null
      /** Name */
      name: string
      /** Description */
      description?: string | null
      /** Coverfileid */
      coverFileId?: number | null
      /** Coverpath */
      coverPath?: string | null
      /**
       * Membercount
       * @default 0
       */
      memberCount: number
      /** Items */
      items?: components['schemas']['FranchiseItem'][]
      /** Createdat */
      createdAt?: string | null
      /** Updatedat */
      updatedAt?: string | null
    }
    /**
     * FranchiseCreate
     * @description 新建通用系列。
     */
    FranchiseCreate: {
      /** Name */
      name: string
      /** Description */
      description?: string | null
    }
    /**
     * FranchiseItem
     * @description 通用系列成员：resourceId 引用 + 手动顺序 + 备注。
     */
    FranchiseItem: {
      /** Resourceid */
      resourceId: number
      /** Title */
      title: string
      type: components['schemas']['ResourceType']
      /** Coverpath */
      coverPath?: string | null
      /**
       * Position
       * @default 0
       */
      position: number
      /** Note */
      note?: string | null
    }
    /**
     * FranchiseItemCreate
     * @description 向通用系列添加成员。
     */
    FranchiseItemCreate: {
      /** Resourceid */
      resourceId: number
      /** Note */
      note?: string | null
    }
    /**
     * FranchiseList
     * @description 通用系列列表。
     */
    FranchiseList: {
      /** Items */
      items?: components['schemas']['Franchise'][]
    }
    /**
     * FranchisePatch
     * @description 更新通用系列（只传需要改的字段）。
     */
    FranchisePatch: {
      /** Name */
      name?: string | null
      /** Description */
      description?: string | null
    }
    /**
     * FranchiseReorder
     * @description 按 resourceId 顺序重排系列成员；未列出的成员保持原顺序追加在后面。
     */
    FranchiseReorder: {
      /** Resourceids */
      resourceIds?: number[]
    }
    /** GameBackupDeleted */
    GameBackupDeleted: {
      /** Deleted */
      deleted: boolean
    }
    /** GameBackupJobList */
    GameBackupJobList: {
      /** Items */
      items?: components['schemas']['GameBackupJobOut'][]
    }
    /** GameBackupJobOut */
    GameBackupJobOut: {
      /** Id */
      id: string
      /** Resourceid */
      resourceId: number
      /**
       * Kind
       * @default backup
       */
      kind: string
      /**
       * Trigger
       * @default manual
       */
      trigger: string
      /**
       * State
       * @default queued
       */
      state: string
      /**
       * Phase
       * @default queued
       */
      phase: string
      /**
       * Processedfiles
       * @default 0
       */
      processedFiles: number
      /**
       * Totalfiles
       * @default 0
       */
      totalFiles: number
      /**
       * Processedbytes
       * @default 0
       */
      processedBytes: number
      /**
       * Totalbytes
       * @default 0
       */
      totalBytes: number
      /** Error */
      error?: string | null
      /**
       * Cancelrequested
       * @default false
       */
      cancelRequested: boolean
      /** Createdat */
      createdAt: string
      /** Startedat */
      startedAt?: string | null
      /** Finishedat */
      finishedAt?: string | null
      /** Backup */
      backup?: string | null
      /**
       * Restoredfiles
       * @default 0
       */
      restoredFiles: number
      /** Prerestorebackup */
      preRestoreBackup?: string | null
    }
    /** GameConfigIn */
    GameConfigIn: {
      /** Savepaths */
      savePaths?: string[]
      /**
       * Launchargs
       * @default
       */
      launchArgs: string
      /**
       * Workingdirectory
       * @default
       */
      workingDirectory: string
      /** Launches */
      launches?: components['schemas']['GameLaunch'][]
      /**
       * Engine
       * @default
       */
      engine: string
      /**
       * Enginelabel
       * @default
       */
      engineLabel: string
      /** Autobackup */
      autoBackup?: boolean | null
    }
    /** GameConfigOut */
    GameConfigOut: {
      /** Resourceid */
      resourceId: number
      /** Savepaths */
      savePaths?: string[]
      /**
       * Launchargs
       * @default
       */
      launchArgs: string
      /**
       * Workingdirectory
       * @default
       */
      workingDirectory: string
      /** Launches */
      launches?: components['schemas']['GameLaunch'][]
      /**
       * Engine
       * @default
       */
      engine: string
      /**
       * Enginelabel
       * @default
       */
      engineLabel: string
      /**
       * Autobackup
       * @default false
       */
      autoBackup: boolean
    }
    /** GameDetectionOut */
    GameDetectionOut: {
      /** Resourceid */
      resourceId: number
      /** Root */
      root: string
      /** Engine */
      engine: string
      /** Enginelabel */
      engineLabel: string
      /** Confidence */
      confidence: number
      /** Evidence */
      evidence?: string[]
      /** Savepaths */
      savePaths?: components['schemas']['SavePathSuggestionOut'][]
      /** Launchcandidates */
      launchCandidates?: components['schemas']['GameLaunchSuggestionOut'][]
      /**
       * Workingdirectory
       * @default
       */
      workingDirectory: string
      /** Notes */
      notes?: string[]
    }
    /** GameLaunch */
    GameLaunch: {
      /**
       * Label
       * @default
       */
      label: string
      /** Path */
      path: string
      /**
       * Args
       * @default
       */
      args: string
    }
    /** GameLaunchResult */
    GameLaunchResult: {
      /** Pid */
      pid: number
      /** Path */
      path: string
      /** Backup */
      backup?: string | null
      /** Backuperror */
      backupError?: string | null
    }
    /** GameLaunchSuggestionOut */
    GameLaunchSuggestionOut: {
      /** Label */
      label: string
      /** Path */
      path: string
      /**
       * Args
       * @default
       */
      args: string
    }
    /** GameLaunchSummary */
    GameLaunchSummary: {
      /** Id */
      id: number
      /** Title */
      title: string
      /** Lastlaunch */
      lastLaunch: string
      /** Launchcount */
      launchCount: number
    }
    /** GameRestoreResult */
    GameRestoreResult: {
      /** Backup */
      backup: string
      /** Restoredfiles */
      restoredFiles: number
      /** Prerestorebackup */
      preRestoreBackup?: string | null
    }
    /** GameSaveBackupList */
    GameSaveBackupList: {
      /** Directory */
      directory: string
      /** Items */
      items?: components['schemas']['GameSaveBackupOut'][]
    }
    /** GameSaveBackupOut */
    GameSaveBackupOut: {
      /** Name */
      name: string
      /** Path */
      path: string
      /** Size */
      size: number
      /** Createdat */
      createdAt: string
    }
    /** GameSessionOut */
    GameSessionOut: {
      /** Id */
      id: number
      /** Resourceid */
      resourceId: number
      /** Startedat */
      startedAt: string
      /** Endedat */
      endedAt?: string | null
      /**
       * Durationseconds
       * @default 0
       */
      durationSeconds: number
      /**
       * Currentseconds
       * @default 0
       */
      currentSeconds: number
      /**
       * Active
       * @default false
       */
      active: boolean
      /**
       * Source
       * @default manual
       */
      source: string
    }
    /** GameStatsOut */
    GameStatsOut: {
      /** Totalseconds */
      totalSeconds: number
      /** Sessioncount */
      sessionCount: number
      /** Lastplayedat */
      lastPlayedAt?: string | null
      /** Lastendedat */
      lastEndedAt?: string | null
      /**
       * Currentseconds
       * @default 0
       */
      currentSeconds: number
      /**
       * Active
       * @default false
       */
      active: boolean
      /** Sessions */
      sessions?: components['schemas']['GameSessionOut'][]
    }
    /** HTTPValidationError */
    HTTPValidationError: {
      /** Detail */
      detail?: components['schemas']['ValidationError'][]
    }
    /** HealthCheck */
    HealthCheck: {
      /** Key */
      key: string
      /** Count */
      count: number
      /** Samples */
      samples: components['schemas']['HealthSample'][]
    }
    /** HealthFixItem */
    HealthFixItem: {
      /** Resourceid */
      resourceId: number
      /** Title */
      title: string
      /** Status */
      status: string
      /** Message */
      message: string
    }
    /** HealthFixRequest */
    HealthFixRequest: {
      /** Key */
      key: string
      /** Resourceids */
      resourceIds?: number[] | null
      /**
       * Dryrun
       * @default false
       */
      dryRun: boolean
    }
    /** HealthFixResult */
    HealthFixResult: {
      /** Fixed */
      fixed: number
      /** Skipped */
      skipped: number
      /** Failed */
      failed: number
      /** Items */
      items: components['schemas']['HealthFixItem'][]
    }
    /**
     * HealthIssue
     * @description 一条问题的资源，供前端「跳转修复」逐个打开。
     */
    HealthIssue: {
      /** Id */
      id: number
      /** Title */
      title: string
      /** Type */
      type: string
      /** Path */
      path?: string | null
      /** Reason */
      reason: string
    }
    /** HealthReport */
    HealthReport: {
      /** Total */
      total: number
      /** Checks */
      checks: components['schemas']['HealthCheck'][]
    }
    /** HealthSample */
    HealthSample: {
      /** Id */
      id: number
      /** Type */
      type: string
      /** Title */
      title: string
    }
    /** HistoryIn */
    HistoryIn: {
      /**
       * Model
       * @default anima
       */
      model: string
      /**
       * Positive
       * @default
       */
      positive: string
      /**
       * Negative
       * @default
       */
      negative: string
      /** Saveid */
      saveId?: number | null
    }
    /**
     * HomeSummary
     * @description 资源工作台聚合。
     */
    HomeSummary: {
      stats: components['schemas']['ResourceStats']
      /** Recent */
      recent: components['schemas']['Resource'][]
      tasks: components['schemas']['TaskSummary']
      /** Activework */
      activeWork?: components['schemas']['Resource'][]
      /** Recentconsumption */
      recentConsumption?: components['schemas']['ConsumptionItem'][]
      /** Collections */
      collections?: components['schemas']['CollectionCard'][]
      /** Savedtimelines */
      savedTimelines?: components['schemas']['SavedView'][]
    }
    /**
     * IgnoredFileOut
     * @description 预览里被忽略的文件：相对路径 + 命中原因代码，不返回绝对路径。
     */
    IgnoredFileOut: {
      /** File */
      file: string
      /** Reason */
      reason: string
    }
    /** ImageResult */
    ImageResult: {
      /**
       * Capability
       * @enum {string}
       */
      capability: 'ocr' | 'vector' | 'caption' | 'tags'
      /**
       * Status
       * @default pending
       * @enum {string}
       */
      status: 'pending' | 'ready' | 'error'
      /** Model */
      model?: string | null
      /** Updatedat */
      updatedAt?: string | null
      /** Error */
      error?: string | null
      /** Caption */
      caption?: string | null
      /** Promptversion */
      promptVersion?: string | null
      /** Legacyocr */
      legacyOcr?: string | null
      /**
       * Lines
       * @default []
       */
      lines: components['schemas']['OCRLine'][]
      /**
       * Tags
       * @default []
       */
      tags: string[]
    }
    /**
     * ImportAiSettings
     * @description 智能导入是否启用 AI 清洗标题。
     */
    ImportAiSettings: {
      /**
       * Aititle
       * @default false
       */
      aiTitle: boolean
    }
    /**
     * ImportCreate
     * @description 创建导入任务。
     */
    ImportCreate: {
      type: components['schemas']['ResourceType']
      sourceKind: components['schemas']['SourceKind']
      /** Paths */
      paths: string[]
      /** Planid */
      planId?: string | null
      storageKind?: components['schemas']['StorageKind'] | null
      /** Timelinevisible */
      timelineVisible?: boolean | null
      /** Mapvisible */
      mapVisible?: boolean | null
      /** Categoryids */
      categoryIds?: number[] | null
      /** Tagnames */
      tagNames?: string[] | null
    }
    /**
     * ImportJob
     * @description 导入进度。
     */
    ImportJob: {
      /** Jobid */
      jobId: string
      /** Taskid */
      taskId?: string | null
      /**
       * Cancelable
       * @default false
       */
      cancelable: boolean
      /**
       * Cancelrequested
       * @default false
       */
      cancelRequested: boolean
      /** Status */
      status: string
      /** Phase */
      phase: string
      /** Total */
      total: number
      /** Done */
      done: number
      /**
       * Percent
       * @default 0
       */
      percent: number
      /** Etaseconds */
      etaSeconds?: number | null
      /** Speedmbps */
      speedMbps?: number | null
      /** Imported */
      imported: number
      /** Skippedduplicate */
      skippedDuplicate: number
      /** Skippederror */
      skippedError: number
      /** Error */
      error?: string | null
      /** Message */
      message?: string | null
      /** Code */
      code?: string | null
      /** Details */
      details?: string[]
    }
    /**
     * ImportJobCreated
     * @description 已接受的导入任务。
     */
    ImportJobCreated: {
      /** Jobid */
      jobId: string
    }
    /**
     * ImportPreviewIn
     * @description 预览请求：只支持整目录。
     */
    ImportPreviewIn: {
      type: components['schemas']['ResourceType']
      /** Path */
      path: string
    }
    /**
     * ImportPreviewOut
     * @description 预览结果：导入会建成什么样。
     */
    ImportPreviewOut: {
      /** Ok */
      ok: boolean
      /** Planid */
      planId?: string | null
      /** Draftid */
      draftId?: string | null
      /** Sourcefiles */
      sourceFiles?: string[]
      /** Title */
      title?: string | null
      /** Duplicates */
      duplicates?: string[]
      /** Code */
      code?: string | null
      /** Message */
      message: string
      /** Details */
      details?: string[]
      /** Ignored */
      ignored?: components['schemas']['IgnoredFileOut'][]
      /**
       * Totalfiles
       * @default 0
       */
      totalFiles: number
      /** Seasons */
      seasons?: components['schemas']['PreviewSeasonOut'][]
      /** Extras */
      extras?: components['schemas']['PreviewExtraOut'][]
    }
    /** ImportRules */
    ImportRules: {
      /** Patterns */
      patterns?: string[]
      /** Extensions */
      extensions?: string[]
      /**
       * Maxdepth
       * @default 0
       */
      maxDepth: number
      /**
       * Minbytes
       * @default 0
       */
      minBytes: number
    }
    /** IndexVersion */
    IndexVersion: {
      /** Id */
      id: number
      /** Modelid */
      modelId: string
      /** Publishedat */
      publishedAt: string
      /** Restorable */
      restorable: boolean
      /** Active */
      active: boolean
    }
    /** LyricsResponse */
    LyricsResponse: {
      /** Format */
      format: string
      /** Content */
      content: string
      /**
       * Source
       * @default file
       */
      source: string
    }
    /**
     * NetworkSettingsOut
     * @description 网络代理：system 跟随系统，manual 使用 proxy_url，off 直连。
     */
    NetworkSettingsOut: {
      /**
       * Mode
       * @default system
       * @enum {string}
       */
      mode: 'system' | 'manual' | 'off'
      /**
       * Proxyurl
       * @default
       */
      proxyUrl: string
      /**
       * Noproxy
       * @default
       */
      noProxy: string
      /**
       * Envlocked
       * @default false
       */
      envLocked: boolean
    }
    /** NetworkSettingsPatch */
    NetworkSettingsPatch: {
      /** Mode */
      mode?: ('system' | 'manual' | 'off') | null
      /** Proxyurl */
      proxyUrl?: string | null
      /** Noproxy */
      noProxy?: string | null
      /** Envlocked */
      envLocked?: boolean | null
    }
    /** NewEpisode */
    NewEpisode: {
      /** Path */
      path: string
      /** Season */
      season: number
      /** Episode */
      episode: number
    }
    /** NewExtra */
    NewExtra: {
      /** Path */
      path: string
      /**
       * Title
       * @default
       */
      title: string
      /** Cover */
      cover?: string | null
    }
    /** NovelChapterOut */
    NovelChapterOut: {
      /** Index */
      index: number
      /** Title */
      title: string
      /** Content */
      content: string
    }
    /** NovelChapterUpdate */
    NovelChapterUpdate: {
      /** Content */
      content: string
      /** Title */
      title?: string | null
    }
    /** NovelEditLogOut */
    NovelEditLogOut: {
      /** Id */
      id: number
      /** Chapterindex */
      chapterIndex: number
      /** Action */
      action: string
      /** Detail */
      detail?: string | null
      /** Createdat */
      createdAt: string
    }
    /** NovelPreviewChapter */
    NovelPreviewChapter: {
      /** Index */
      index: number
      /** Title */
      title: string
      /** Content */
      content: string
    }
    /** NovelPreviewOut */
    NovelPreviewOut: {
      /** Chapters */
      chapters: components['schemas']['NovelPreviewChapter'][]
      /** Hits */
      hits: components['schemas']['NovelRuleHitOut'][]
    }
    /** NovelProgressIn */
    NovelProgressIn: {
      /**
       * Mode
       * @default native
       */
      mode: string
      /**
       * Locatortype
       * @default text
       */
      locatorType: string
      /** Locator */
      locator?: string | null
      /**
       * Percent
       * @default 0
       */
      percent: number
    }
    /** NovelProgressOut */
    NovelProgressOut: {
      /**
       * Mode
       * @default native
       */
      mode: string
      /**
       * Locatortype
       * @default text
       */
      locatorType: string
      /** Locator */
      locator?: string | null
      /**
       * Percent
       * @default 0
       */
      percent: number
      /** Updatedat */
      updatedAt?: string | null
    }
    /** NovelRuleHitOut */
    NovelRuleHitOut: {
      /** Ruleid */
      ruleId?: number | null
      /** Name */
      name: string
      /** Matches */
      matches: number
    }
    /** NovelRuleIn */
    NovelRuleIn: {
      /** Name */
      name: string
      /** Pattern */
      pattern: string
      /**
       * Replacement
       * @default
       */
      replacement: string
      /**
       * Enabled
       * @default true
       */
      enabled: boolean
    }
    /** NovelRuleOut */
    NovelRuleOut: {
      /** Name */
      name: string
      /** Pattern */
      pattern: string
      /**
       * Replacement
       * @default
       */
      replacement: string
      /**
       * Enabled
       * @default true
       */
      enabled: boolean
      /** Id */
      id: number
      /** Builtin */
      builtin: boolean
    }
    /** NovelRulePatch */
    NovelRulePatch: {
      /** Name */
      name?: string | null
      /** Pattern */
      pattern?: string | null
      /** Replacement */
      replacement?: string | null
      /** Enabled */
      enabled?: boolean | null
    }
    /** OCRLine */
    OCRLine: {
      /** Text */
      text: string
      /** Confidence */
      confidence: number
      /** Box */
      box: [number, number][]
    }
    /**
     * OcrEngine
     * @description 保留下载地址字段只为兼容旧客户端；内置引擎不需要下载。
     */
    OcrEngine: {
      /** Installed */
      installed: boolean
      /** Version */
      version?: string | null
      /** Path */
      path?: string | null
      /**
       * Languages
       * @default []
       */
      languages: string[]
      /**
       * Downloadurl
       * @default
       */
      downloadUrl: string
    }
    /** OcrPage */
    OcrPage: {
      /** Index */
      index: number
      /** Text */
      text: string
    }
    /**
     * OcrRequest
     * @description ``language`` / ``psm`` 保留以兼容旧客户端；psm 对 RapidOCR 不再生效。
     */
    OcrRequest: {
      /** Resourceid */
      resourceId: number
      /**
       * Language
       * @default chi_sim
       */
      language: string
      /**
       * Psm
       * @default 3
       */
      psm: number
      /**
       * Maxpages
       * @default 50
       */
      maxPages: number
    }
    /** OcrResult */
    OcrResult: {
      /** Pages */
      pages: components['schemas']['OcrPage'][]
      /** Totalpages */
      totalPages: number
      /** Truncated */
      truncated: boolean
      /** Text */
      text: string
      /**
       * Cached
       * @default false
       */
      cached: boolean
    }
    /**
     * OcrStarted
     * @description 识别已排队：前端拿 task_id 轮询进度。
     */
    OcrStarted: {
      /** Taskid */
      taskId: string
      /** State */
      state: string
      /** Engine */
      engine: string
      /**
       * Cached
       * @default false
       */
      cached: boolean
    }
    /** OcrTaskOut */
    OcrTaskOut: {
      /** Taskid */
      taskId: string
      /** Engine */
      engine: string
      /** State */
      state: string
      /**
       * Done
       * @default 0
       */
      done: number
      /**
       * Total
       * @default 0
       */
      total: number
      /**
       * Percent
       * @default 0
       */
      percent: number
      /** Error */
      error?: string | null
      /** Pages */
      pages?: components['schemas']['OcrPage'][] | null
      /** Text */
      text?: string | null
      /**
       * Totalpages
       * @default 0
       */
      totalPages: number
      /**
       * Truncated
       * @default false
       */
      truncated: boolean
      /**
       * Failedpages
       * @default []
       */
      failedPages: number[]
      /**
       * Cached
       * @default false
       */
      cached: boolean
      /**
       * Retryable
       * @default false
       */
      retryable: boolean
    }
    /** OpenFolderRequest */
    OpenFolderRequest: {
      /** Resourceid */
      resourceId: number
    }
    /** OpenFolderResult */
    OpenFolderResult: {
      /** Opened */
      opened: boolean
    }
    /**
     * ParseRulesOut
     * @description 视频文件名解析规则（每行一条正则，命名组 title/author/bv/ep/date）。
     */
    ParseRulesOut: {
      /**
       * Rules
       * @default []
       */
      rules: string[]
      /**
       * Titlewithep
       * @default false
       */
      titleWithEp: boolean
      /**
       * Autocollection
       * @default false
       */
      autoCollection: boolean
    }
    /** ParseRulesPatch */
    ParseRulesPatch: {
      /** Rules */
      rules?: string[] | null
      /** Titlewithep */
      titleWithEp?: boolean | null
      /** Autocollection */
      autoCollection?: boolean | null
    }
    /** PdfAnnotationIn */
    PdfAnnotationIn: {
      /** Page */
      page: number
      /** Note */
      note: string
    }
    /** PdfAnnotationOut */
    PdfAnnotationOut: {
      /** Id */
      id: number
      /** Page */
      page: number
      /** Note */
      note: string
      /** Createdat */
      createdAt?: string | null
    }
    /** Person */
    Person: {
      /** Id */
      id?: number | null
      /** Name */
      name: string
      /** Description */
      description?: string | null
      /** Coverresourceid */
      coverResourceId?: number | null
      /** Coverpath */
      coverPath?: string | null
      /** Aliases */
      aliases?: string[]
      /**
       * Resourcecount
       * @default 0
       */
      resourceCount: number
      /** Createdat */
      createdAt?: string | null
      /** Updatedat */
      updatedAt?: string | null
    }
    /** PersonBrief */
    PersonBrief: {
      /** Id */
      id: number
      /** Name */
      name: string
      /** Role */
      role?: string | null
      /** Character */
      character?: string | null
    }
    /** PersonCreate */
    PersonCreate: {
      /** Name */
      name: string
      /** Description */
      description?: string | null
      /** Coverresourceid */
      coverResourceId?: number | null
      /** Aliases */
      aliases?: string[]
    }
    /** PersonList */
    PersonList: {
      /** Items */
      items?: components['schemas']['Person'][]
    }
    /** PersonMergeRequest */
    PersonMergeRequest: {
      /** Sourceid */
      sourceId: number
    }
    /** PersonPatch */
    PersonPatch: {
      /** Name */
      name?: string | null
      /** Description */
      description?: string | null
      /** Coverresourceid */
      coverResourceId?: number | null
      /** Aliases */
      aliases?: string[] | null
    }
    /** PersonProfileUpdate */
    PersonProfileUpdate: {
      /**
       * Bio
       * @default
       */
      bio: string
      /**
       * Avatar Url
       * @default
       */
      avatar_url: string
      /** Links */
      links?: string[]
    }
    /**
     * PersonRoleUpdate
     * @description 设置该资源下某人的角色/角色名；空串/null 表示清除，未传字段保持不变。
     */
    PersonRoleUpdate: {
      /** Role */
      role?: string | null
      /** Character */
      character?: string | null
    }
    /** PhotoBackfillResult */
    PhotoBackfillResult: {
      /**
       * Scanned
       * @default 0
       */
      scanned: number
      /**
       * Takenatupdated
       * @default 0
       */
      takenAtUpdated: number
      /**
       * Gpsupdated
       * @default 0
       */
      gpsUpdated: number
      /**
       * Skipped
       * @default 0
       */
      skipped: number
      /**
       * Failed
       * @default 0
       */
      failed: number
    }
    /**
     * PhotoBurstGroup
     * @description 一组连拍照片；items 按拍摄时间升序，takenAt 是组内最早一张的时间。
     */
    PhotoBurstGroup: {
      /** Burstid */
      burstId: string
      /** Takenat */
      takenAt: string
      /** Count */
      count: number
      /** Items */
      items: components['schemas']['PhotoBurstItem'][]
    }
    /**
     * PhotoBurstItem
     * @description 连拍组内的一张图片，字段与照片墙 tile 对齐。
     */
    PhotoBurstItem: {
      /** Id */
      id: number
      /** Title */
      title: string
      /** Thumburl */
      thumbUrl: string
      /** Width */
      width: number | null
      /** Height */
      height: number | null
      /** Takenat */
      takenAt: string
    }
    /** PhotoBurstList */
    PhotoBurstList: {
      /** Groups */
      groups: components['schemas']['PhotoBurstGroup'][]
    }
    /** PhotoTile */
    PhotoTile: {
      /** Id */
      id: number
      /**
       * Title
       * @default
       */
      title: string
      /**
       * Kind
       * @default image
       * @enum {string}
       */
      kind: 'image' | 'video'
      /** Width */
      width?: number | null
      /** Height */
      height?: number | null
      /** Duration */
      duration?: number | null
      /** Thumbnailpath */
      thumbnailPath?: string | null
      /** Takenat */
      takenAt?: string | null
      /** Lat */
      lat?: number | null
      /** Lng */
      lng?: number | null
    }
    /** PhotoTimeline */
    PhotoTimeline: {
      /** Days */
      days?: components['schemas']['PhotoTimelineDay'][]
      /**
       * Unknowncount
       * @default 0
       */
      unknownCount: number
      /** Unknownphotos */
      unknownPhotos?: components['schemas']['PhotoTile'][]
      /**
       * Total
       * @default 0
       */
      total: number
      /**
       * Hasmore
       * @default false
       */
      hasMore: boolean
      /** Nextcursor */
      nextCursor?: string | null
    }
    /** PhotoTimelineDay */
    PhotoTimelineDay: {
      /** Date */
      date: string
      /** Count */
      count: number
      /** Photos */
      photos?: components['schemas']['PhotoTile'][]
    }
    /** PinIn */
    PinIn: {
      /**
       * Pinned
       * @default true
       */
      pinned: boolean
    }
    /** PlanRevision */
    PlanRevision: {
      /** Files */
      files: components['schemas']['FileAssignment'][]
    }
    /**
     * PlaybackProgressIn
     * @description 上报播放进度。
     */
    PlaybackProgressIn: {
      /** Fileid */
      fileId: number
      /**
       * Position
       * @default 0
       */
      position: number
      /** Duration */
      duration?: number | null
    }
    /**
     * PlaybackProgressOut
     * @description 单个文件的播放进度。
     */
    PlaybackProgressOut: {
      /** Fileid */
      fileId: number
      /** Resourceid */
      resourceId: number
      /** Position */
      position: number
      /** Duration */
      duration?: number | null
      /**
       * Completed
       * @default false
       */
      completed: boolean
      /** Updatedat */
      updatedAt?: string | null
    }
    /** PreviewEpisodeOut */
    PreviewEpisodeOut: {
      /** Season */
      season: number
      /** Episode */
      episode: number
      /** Title */
      title?: string | null
      /** File */
      file: string
    }
    /** PreviewExtraOut */
    PreviewExtraOut: {
      /** Title */
      title: string
      /** File */
      file: string
    }
    /** PreviewSeasonOut */
    PreviewSeasonOut: {
      /** Season */
      season: number
      /** Episodes */
      episodes?: components['schemas']['PreviewEpisodeOut'][]
    }
    /**
     * PrivacyPasswordIn
     * @description 设置/修改隐私密码。
     */
    PrivacyPasswordIn: {
      /** Password */
      password: string
      /** Currentpassword */
      currentPassword?: string | null
    }
    /**
     * PrivacyState
     * @description 隐私库状态：是否已设置密码、当前是否解锁、空闲超时。
     */
    PrivacyState: {
      /**
       * Configured
       * @default false
       */
      configured: boolean
      /**
       * Unlocked
       * @default false
       */
      unlocked: boolean
      /** Unlockeduntil */
      unlockedUntil?: string | null
      /**
       * Idleminutes
       * @default 30
       */
      idleMinutes: number
    }
    /**
     * PrivacyUnlockIn
     * @description 输入隐私密码解锁。
     */
    PrivacyUnlockIn: {
      /** Password */
      password: string
    }
    /** ReleaseRelocationRequest */
    ReleaseRelocationRequest: {
      /** Releasetoken */
      releaseToken: string
    }
    /**
     * RelocateRequest
     * @description 数据目录迁移：目标文件夹（必须为空）。
     */
    RelocateRequest: {
      /** Targetdir */
      targetDir: string
    }
    /** RelocateResult */
    RelocateResult: {
      /** Releasetoken */
      releaseToken?: string | null
      /** Dataroot */
      dataRoot: string
      /** Dbpath */
      dbPath: string
      /** Librarypath */
      libraryPath: string
      /** Copiedbytes */
      copiedBytes: number
    }
    /**
     * RelocateStatusOut
     * @description 迁移进度：phase 为 idle/preparing/copying/rewriting/done/error。
     */
    RelocateStatusOut: {
      /** Phase */
      phase: string
      /**
       * Copiedbytes
       * @default 0
       */
      copiedBytes: number
      /**
       * Totalbytes
       * @default 0
       */
      totalBytes: number
      /** Current */
      current?: string | null
      /** Message */
      message?: string | null
    }
    /** RenameFiles */
    RenameFiles: {
      /** Season */
      season: number
      /**
       * Dryrun
       * @default false
       */
      dryRun: boolean
    }
    /** ReplaceFile */
    ReplaceFile: {
      /** Path */
      path: string
    }
    /** ReprocessResult */
    ReprocessResult: {
      /** Processed */
      processed: number
      /** Metadata */
      metadata: number
      /** Missing */
      missing: number
    }
    /**
     * Resource
     * @description 库内一条资源。图片/视频是单文件作品；anime/av 是整部作品，集在 seasons/episodes。
     */
    Resource: {
      /** Id */
      id?: number | null
      type: components['schemas']['ResourceType']
      /** @default owned */
      storageKind: components['schemas']['StorageKind']
      /**
       * Title
       * @default
       */
      title: string
      /** Description */
      description?: string | null
      /** Synopsis */
      synopsis?: string | null
      catalog?: components['schemas']['WorkCatalog'] | null
      /** Author */
      author?: string | null
      /** Rating */
      rating?: number | null
      /** Coverpath */
      coverPath?: string | null
      /** Thumbnailpath */
      thumbnailPath?: string | null
      /** @default active */
      status: components['schemas']['ResourceStatus']
      /**
       * Private
       * @default false
       */
      private: boolean
      /** Deletedat */
      deletedAt?: string | null
      /** Lastscrapedat */
      lastScrapedAt?: string | null
      /** Scrapedsource */
      scrapedSource?: string | null
      /** Sourcename */
      sourceName?: string | null
      /** Extra */
      extra?: {
        [key: string]: unknown
      }
      /**
       * Scrapepending
       * @default false
       */
      scrapePending: boolean
      /** Timelinevisible */
      timelineVisible?: boolean | null
      /** Mapvisible */
      mapVisible?: boolean | null
      /** Characters */
      characters?: components['schemas']['CharacterBrief'][]
      /** Persons */
      persons?: components['schemas']['PersonBrief'][]
      /** Createdat */
      createdAt?: string | null
      /** Updatedat */
      updatedAt?: string | null
      /** Categories */
      categories?: components['schemas']['Category'][]
      /** Tags */
      tags?: components['schemas']['Tag'][]
      /** Files */
      files?: components['schemas']['ResourceFile'][]
      /** Todos */
      todos?: components['schemas']['ResourceTodo'][]
      /** Seasons */
      seasons?: components['schemas']['SeriesSeason'][]
      /** Extras */
      extras?: components['schemas']['SeriesExtra'][]
    }
    /**
     * ResourceBatchFailedItem
     * @description 单条失败原因。
     */
    ResourceBatchFailedItem: {
      /** Id */
      id: number
      /** Message */
      message: string
    }
    /**
     * ResourceBatchRequest
     * @description 批量操作（移回收站/恢复/彻底删除/批量打标）；ids 去重后逐条处理，200 返回每项结果。
     */
    ResourceBatchRequest: {
      /**
       * Action
       * @enum {string}
       */
      action:
        | 'trash'
        | 'restore'
        | 'purge'
        | 'add_tags'
        | 'add_categories'
        | 'remove_categories'
        | 'add_characters'
        | 'remove_characters'
        | 'add_persons'
        | 'remove_persons'
        | 'hide'
        | 'unhide'
      /** Ids */
      ids: number[]
      /** Tagnames */
      tagNames?: string[] | null
      /** Categoryids */
      categoryIds?: number[] | null
      /** Characterids */
      characterIds?: number[] | null
      /** Personids */
      personIds?: number[] | null
    }
    /**
     * ResourceBatchResult
     * @description 批量结果：已成功 id 与失败清单。
     */
    ResourceBatchResult: {
      /** Ok */
      ok?: number[]
      /** Failed */
      failed?: components['schemas']['ResourceBatchFailedItem'][]
    }
    /** ResourceCreditInput */
    ResourceCreditInput: {
      /** Creatorid */
      creatorId: number
      /** Role */
      role: string
      /**
       * Position
       * @default 0
       */
      position: number
      /** Credit */
      credit?: string | null
    }
    /** ResourceCreditOut */
    ResourceCreditOut: {
      /** Creatorid */
      creatorId: number
      /** Creatorname */
      creatorName: string
      /** Role */
      role: string
      /**
       * Position
       * @default 0
       */
      position: number
      /** Credit */
      credit?: string | null
      /**
       * Source
       * @default manual
       */
      source: string
    }
    /** ResourceCreditsOut */
    ResourceCreditsOut: {
      /** Resourceid */
      resourceId: number
      /** Author */
      author?: string | null
      /** Credits */
      credits?: components['schemas']['ResourceCreditOut'][]
    }
    /** ResourceCreditsPut */
    ResourceCreditsPut: {
      /** Credits */
      credits?: components['schemas']['ResourceCreditInput'][]
    }
    /**
     * ResourceFile
     * @description 资源关联的物理文件。一个资源可含多文件（如视频+字幕）。
     */
    ResourceFile: {
      /** Id */
      id?: number | null
      /** Resourceid */
      resourceId: number
      /** Path */
      path: string
      /** Contenturl */
      contentUrl?: string | null
      /** Sha256 */
      sha256?: string | null
      /** Size */
      size?: number | null
      /** Format */
      format?: string | null
      /**
       * Role
       * @default primary
       */
      role: string
      /** Duration */
      duration?: number | null
      /** Width */
      width?: number | null
      /** Height */
      height?: number | null
      /** Codec */
      codec?: string | null
      /** Fps */
      fps?: number | null
      /** Bitrate */
      bitrate?: number | null
      /** Audiocodec */
      audioCodec?: string | null
      /** Audiochannels */
      audioChannels?: number | null
      /** Audiolanguage */
      audioLanguage?: string | null
      /** Exiftakenat */
      exifTakenAt?: string | null
      /** Exiflat */
      exifLat?: number | null
      /** Exiflng */
      exifLng?: number | null
      /** Exifcamera */
      exifCamera?: string | null
      /** Exiflens */
      exifLens?: string | null
      /** Exifiso */
      exifIso?: number | null
      /** Exifaperture */
      exifAperture?: string | null
      /** Exifshutter */
      exifShutter?: string | null
      /** Iccprofile */
      iccProfile?: string | null
      /** Colorspace */
      colorSpace?: string | null
      /** Dominantcolor */
      dominantColor?: string | null
      /** Createdat */
      createdAt?: string | null
    }
    /**
     * ResourcePage
     * @description 资源列表分页信封。全库混排时 items 含 Resource 与 CollectionCard。
     */
    ResourcePage: {
      /** Items */
      items: (components['schemas']['Resource'] | components['schemas']['CollectionCard'])[]
      /** Total */
      total?: number | null
      /** Limit */
      limit: number
      /** Offset */
      offset: number
      /** Hasmore */
      hasMore: boolean
      /** Nextcreatedat */
      nextCreatedAt?: string | null
      /** Nextid */
      nextId?: number | null
      /** Nextkey */
      nextKey?: string | null
    }
    /**
     * ResourcePatch
     * @description 资源部分更新。tag_names 若出现则替换标签；category_ids 为空数组时清空分类。
     */
    ResourcePatch: {
      /** Title */
      title?: string | null
      /** Description */
      description?: string | null
      /** Synopsis */
      synopsis?: string | null
      /** Author */
      author?: string | null
      /** Rating */
      rating?: number | null
      /** Categoryids */
      categoryIds?: number[] | null
      /** Tagnames */
      tagNames?: string[] | null
      /** Exiftakenat */
      exifTakenAt?: string | null
      /** Timelinevisible */
      timelineVisible?: boolean | null
      /** Mapvisible */
      mapVisible?: boolean | null
      /** Characterids */
      characterIds?: number[] | null
      /** Personids */
      personIds?: number[] | null
      /** Magnets */
      magnets?: string[] | null
    }
    /**
     * ResourceSortField
     * @description 列表排序字段（JSON camelCase）。
     * @enum {string}
     */
    ResourceSortField:
      | 'createdAt'
      | 'updatedAt'
      | 'title'
      | 'rating'
      | 'size'
      | 'width'
      | 'height'
      | 'pixelArea'
      | 'takenAt'
      | 'duration'
      | 'resolution'
      | 'bitrate'
      | 'pageCount'
      | 'episodeCount'
    /**
     * ResourceStats
     * @description 资源库统计概览。
     */
    ResourceStats: {
      /** Bytype */
      byType?: {
        [key: string]: number
      }
      /** Previewsbytype */
      previewsByType?: {
        [key: string]: string[]
      }
      /**
       * Totalsizebytes
       * @default 0
       */
      totalSizeBytes: number
      /**
       * Trashedcount
       * @default 0
       */
      trashedCount: number
      /**
       * Lostcount
       * @default 0
       */
      lostCount: number
    }
    /**
     * ResourceStatus
     * @description 资源状态：正常 / 回收站（软删）/ 文件丢失。
     * @enum {string}
     */
    ResourceStatus: 'active' | 'trashed' | 'lost'
    /**
     * ResourceTodo
     * @description 挂在单条资源上的待办。
     */
    ResourceTodo: {
      /** Id */
      id?: number | null
      /** Resourceid */
      resourceId: number
      /** Content */
      content: string
      /**
       * Done
       * @default false
       */
      done: boolean
      /**
       * Sort
       * @default 0
       */
      sort: number
      /** Createdat */
      createdAt?: string | null
    }
    /**
     * ResourceType
     * @description 资源类型。anime/av 是作品行，不是单集文件。
     * @enum {string}
     */
    ResourceType:
      | 'image'
      | 'video'
      | 'movie'
      | 'anime'
      | 'av'
      | 'audio'
      | 'novel'
      | 'game'
      | 'model'
      | 'comic'
      | 'work_directory'
    /** RestorePrepareRequest */
    RestorePrepareRequest: {
      /** Path */
      path: string
    }
    /** RestorePrepareResult */
    RestorePrepareResult: {
      /** Path */
      path: string
      /**
       * Restartrequired
       * @default true
       */
      restartRequired: boolean
    }
    /**
     * ResumeItem
     * @description 继续观看条目。
     */
    ResumeItem: {
      /** Resourceid */
      resourceId: number
      /** Fileid */
      fileId: number
      /** Title */
      title: string
      /** Type */
      type: string
      /** Coverpath */
      coverPath?: string | null
      /** Position */
      position: number
      /** Duration */
      duration?: number | null
      /**
       * Percent
       * @default 0
       */
      percent: number
      /** Seasonnumber */
      seasonNumber?: number | null
      /** Episodenumber */
      episodeNumber?: number | null
      /** Updatedat */
      updatedAt?: string | null
    }
    /**
     * ResumePage
     * @description 继续观看列表。
     */
    ResumePage: {
      /** Items */
      items?: components['schemas']['ResumeItem'][]
      /**
       * Total
       * @default 0
       */
      total: number
    }
    /** SaveIn */
    SaveIn: {
      /** Title */
      title: string
      /**
       * Model
       * @default anima
       */
      model: string
      /**
       * Positive
       * @default
       */
      positive: string
      /**
       * Negative
       * @default
       */
      negative: string
      /** Note */
      note?: string | null
      /** Params */
      params?:
        | {
            [key: string]: unknown
          }
        | string
        | null
      /** Categories */
      categories?: string[] | null
      /**
       * Favorite
       * @default false
       */
      favorite: boolean
      /** Resourceid */
      resourceId?: number | null
      /** Imagedata */
      imageData?: string | null
      /** Tags */
      tags?: string[]
    }
    /** SavePatch */
    SavePatch: {
      /** Title */
      title?: string | null
      /** Model */
      model?: string | null
      /** Positive */
      positive?: string | null
      /** Negative */
      negative?: string | null
      /** Note */
      note?: string | null
      /** Params */
      params?:
        | {
            [key: string]: unknown
          }
        | string
        | null
      /** Categories */
      categories?: string[] | null
      /** Favorite */
      favorite?: boolean | null
      /** Imagedata */
      imageData?: string | null
      /** Tags */
      tags?: string[] | null
    }
    /** SavePathSuggestionOut */
    SavePathSuggestionOut: {
      /** Path */
      path: string
      /** Exists */
      exists: boolean
      /** Label */
      label: string
    }
    /** SavedView */
    SavedView: {
      /** Id */
      id?: number | null
      /**
       * Kind
       * @default timeline
       */
      kind: string
      /**
       * Scope
       * @default image
       */
      scope: string
      /** Name */
      name: string
      filters?: components['schemas']['SavedViewFilters']
      /**
       * Sort
       * @default takenAt
       */
      sort: string
      /** Createdat */
      createdAt?: string | null
      /** Updatedat */
      updatedAt?: string | null
    }
    /** SavedViewCreate */
    SavedViewCreate: {
      /**
       * Kind
       * @default timeline
       * @enum {string}
       */
      kind: 'timeline' | 'map'
      /**
       * Scope
       * @default image
       * @enum {string}
       */
      scope: 'image' | 'video' | 'media'
      type?: components['schemas']['ResourceType'] | null
      /** Name */
      name: string
      filters?: components['schemas']['SavedViewFilters']
      /**
       * Sort
       * @default takenAt
       */
      sort: string
    }
    /**
     * SavedViewFilters
     * @description 时间线规则：图片/视频各自包含与排除；无成员表。
     */
    SavedViewFilters: {
      image?: components['schemas']['CategoryRule']
      video?: components['schemas']['CategoryRule']
      /** Tagids */
      tagIds?: number[]
      /** Characterids */
      characterIds?: number[]
      /** Personids */
      personIds?: number[]
      /** Datefrom */
      dateFrom?: string | null
      /** Dateto */
      dateTo?: string | null
      /**
       * Includeuntimed
       * @default false
       */
      includeUntimed: boolean
    }
    /** SavedViewList */
    SavedViewList: {
      /** Items */
      items: components['schemas']['SavedView'][]
    }
    /** SavedViewPatch */
    SavedViewPatch: {
      /** Scope */
      scope?: ('image' | 'video' | 'media') | null
      /** Name */
      name?: string | null
      filters?: components['schemas']['SavedViewFilters'] | null
      /** Sort */
      sort?: string | null
    }
    /** ScrapeJobCreate */
    ScrapeJobCreate: {
      /** Resourceid */
      resourceId: number
      /** Query */
      query?: string | null
      /** Season */
      season?: number | null
    }
    /** ScrapeSelect */
    ScrapeSelect: {
      /** Candidateid */
      candidateId: number
      /** Season */
      season?: number | null
      /** Coverurl */
      coverUrl?: string | null
      /**
       * Applytitle
       * @default true
       */
      applyTitle: boolean
      /**
       * Applysynopsis
       * @default true
       */
      applySynopsis: boolean
      /**
       * Applyauthor
       * @default true
       */
      applyAuthor: boolean
      /**
       * Applytags
       * @default true
       */
      applyTags: boolean
      /**
       * Applycatalog
       * @default true
       */
      applyCatalog: boolean
      /**
       * Applycover
       * @default true
       */
      applyCover: boolean
      /**
       * Replaceusercover
       * @default false
       */
      replaceUserCover: boolean
    }
    /** ScrapeSettingsPatch */
    ScrapeSettingsPatch: {
      /** Tmdbapikey */
      tmdbApiKey?: string | null
      /** Bangumiaccesstoken */
      bangumiAccessToken?: string | null
      /** Mikanbaseurl */
      mikanBaseUrl?: string | null
      /** Providers */
      providers?: {
        [key: string]: boolean
      } | null
    }
    /** SeasonMerge */
    SeasonMerge: {
      /** Source */
      source: number
      /** Target */
      target: number
    }
    /** SeasonSplit */
    SeasonSplit: {
      /** Season */
      season: number
      /** Fromepisode */
      fromEpisode: number
      /** Target */
      target: number
    }
    /**
     * SeedDemoResult
     * @description 空库示例种子结果：created 为本次写入条数（已有内容时为 0），total 为写入后资源总数。
     */
    SeedDemoResult: {
      /** Created */
      created: number
      /** Total */
      total: number
    }
    /**
     * SeriesEpisode
     * @description 一集：挂在季下，指向 files 行，本身不是 Resource。
     */
    SeriesEpisode: {
      /** Id */
      id?: number | null
      /** Fileid */
      fileId: number
      /** Episodenumber */
      episodeNumber: number
      /** Title */
      title?: string | null
      /** Duration */
      duration?: number | null
      /** Width */
      width?: number | null
      /** Height */
      height?: number | null
      /** Coverurl */
      coverUrl?: string | null
      /**
       * Hascover
       * @default false
       */
      hasCover: boolean
      /**
       * Hassubtitles
       * @default false
       */
      hasSubtitles: boolean
      /** Subtitlegroup */
      subtitleGroup?: string | null
    }
    /**
     * SeriesExtra
     * @description 特典：挂在作品下，不计入正片集数。
     */
    SeriesExtra: {
      /** Id */
      id?: number | null
      /** Fileid */
      fileId: number
      /**
       * Title
       * @default
       */
      title: string
      /** Duration */
      duration?: number | null
      /** Coverurl */
      coverUrl?: string | null
      /**
       * Hascover
       * @default false
       */
      hasCover: boolean
    }
    /**
     * SeriesSeason
     * @description 一季。站点条目按季独立，所以档案/简介/封面都挂在季上。
     */
    SeriesSeason: {
      /** Id */
      id?: number | null
      /** Seasonnumber */
      seasonNumber: number
      /** Title */
      title?: string | null
      catalog?: components['schemas']['WorkCatalog'] | null
      /** Synopsis */
      synopsis?: string | null
      /** Coverurl */
      coverUrl?: string | null
      /**
       * Hascover
       * @default false
       */
      hasCover: boolean
      /** Scrapedsource */
      scrapedSource?: string | null
      /** Lastscrapedat */
      lastScrapedAt?: string | null
      /** Episodes */
      episodes?: components['schemas']['SeriesEpisode'][]
    }
    /**
     * SettingsExport
     * @description 可导入导出的设置快照。
     *
     *     默认导出不含凭证（secrets 为空）；只有用户显式选择导出凭证并设置口令时，
     *     才会用成对加密的 secrets_encrypted 携带。secrets 字段保留用于兼容旧导入。
     */
    SettingsExport: {
      /**
       * Version
       * @default 1
       * @constant
       */
      version: 1
      /** Exportedat */
      exportedAt: string
      /**
       * Providers
       * @default {}
       */
      providers: {
        [key: string]: boolean
      }
      /**
       * Channels
       * @default {}
       */
      channels: {
        [key: string]: components['schemas']['ChannelSetting']
      }
      /**
       * Watchdirs
       * @default {}
       */
      watchDirs: {
        [key: string]: string[]
      }
      /**
       * Watchexcludes
       * @default []
       */
      watchExcludes: string[]
      parse: components['schemas']['ParseRulesOut']
      network: components['schemas']['NetworkSettingsOut']
      /**
       * Secrets
       * @default {}
       */
      secrets: {
        [key: string]: string
      }
      secretsEncrypted?: components['schemas']['EncryptedSecrets'] | null
    }
    /**
     * SettingsExportRequest
     * @description 显式导出加密凭证时的口令。
     */
    SettingsExportRequest: {
      /** Passphrase */
      passphrase: string
    }
    /** SettingsImport */
    SettingsImport: {
      /**
       * Version
       * @default 1
       */
      version: number
      /** Exportedat */
      exportedAt?: string | null
      /** Providers */
      providers?: {
        [key: string]: boolean
      } | null
      /** Channels */
      channels?: {
        [key: string]: components['schemas']['ChannelSetting']
      } | null
      /** Watchdirs */
      watchDirs?: {
        [key: string]: string[]
      } | null
      /** Watchexcludes */
      watchExcludes?: string[] | null
      parse?: components['schemas']['ParseRulesPatch'] | null
      network?: components['schemas']['NetworkSettingsPatch'] | null
      /** Secrets */
      secrets?: {
        [key: string]: string
      } | null
      secretsEncrypted?: components['schemas']['EncryptedSecrets'] | null
      /** Passphrase */
      passphrase?: string | null
    }
    /**
     * SourceKind
     * @description 导入来源：文件或多文件 / 一次选目录。
     * @enum {string}
     */
    SourceKind: 'file' | 'directory'
    /**
     * StorageKind
     * @description 文件落盘：库内副本 / 源路径登记。
     * @enum {string}
     */
    StorageKind: 'owned' | 'indexed'
    /**
     * SubtitleAdd
     * @description 添加字幕：本机已存在的字幕路径；`episode_id` 为空表示资源级（视频）。
     */
    SubtitleAdd: {
      /** Path */
      path: string
      /** Episodeid */
      episodeId?: number | null
    }
    /** SubtitleHit */
    SubtitleHit: {
      /** Resourceid */
      resourceId: number
      resourceType: components['schemas']['ResourceType']
      /** Fileid */
      fileId: number
      /** Trackid */
      trackId: number
      /** Ordinal */
      ordinal: number
      /** Title */
      title: string
      /** Tracktitle */
      trackTitle: string | null
      /** Startms */
      startMs: number
      /** Endms */
      endMs: number
      /** Excerpt */
      excerpt: string
    }
    /** SubtitleItem */
    SubtitleItem: {
      /** Id */
      id: number
      /** Episode Id */
      episode_id?: number | null
      /** File Id */
      file_id: number
      /** Label */
      label: string
      /** Language */
      language?: string | null
      /**
       * Renderable
       * @default false
       */
      renderable: boolean
      /** Format */
      format?: string | null
      /** Url */
      url: string
    }
    /** SuggestionApplyRequest */
    SuggestionApplyRequest: {
      /** Ids */
      ids?: number[] | null
      /** Groups */
      groups?: components['schemas']['SuggestionGroupKey'][] | null
      /** Minconfidence */
      minConfidence?: number | null
    }
    /** SuggestionApplyResult */
    SuggestionApplyResult: {
      /**
       * Accepted
       * @default 0
       */
      accepted: number
      /**
       * Skipped
       * @default 0
       */
      skipped: number
      /**
       * Updatedresources
       * @default 0
       */
      updatedResources: number
    }
    /**
     * SuggestionGroup
     * @description 一批同值建议。
     */
    SuggestionGroup: {
      /** Field */
      field: string
      /** Value */
      value?: {
        [key: string]: unknown
      } | null
      /** Source */
      source: string
      /** Confidence */
      confidence: number
      /** Count */
      count: number
      /** Reasons */
      reasons?: string[]
      /** Suggestionids */
      suggestionIds?: number[]
      /** Sampleresourceids */
      sampleResourceIds?: number[]
    }
    /** SuggestionGroupKey */
    SuggestionGroupKey: {
      /** Field */
      field: string
      /** Value */
      value?: {
        [key: string]: unknown
      } | null
    }
    /** SuggestionPage */
    SuggestionPage: {
      /** Groups */
      groups?: components['schemas']['SuggestionGroup'][]
      /**
       * Total
       * @default 0
       */
      total: number
    }
    /** SuggestionRejectRequest */
    SuggestionRejectRequest: {
      /** Ids */
      ids?: number[] | null
      /** Groups */
      groups?: components['schemas']['SuggestionGroupKey'][] | null
      /** All */
      all?: boolean | null
    }
    /** SuggestionRejectResult */
    SuggestionRejectResult: {
      /**
       * Rejected
       * @default 0
       */
      rejected: number
    }
    /** SuggestionSummary */
    SuggestionSummary: {
      /**
       * Pending
       * @default 0
       */
      pending: number
      /**
       * Highconfidence
       * @default 0
       */
      highConfidence: number
      /**
       * Jobs
       * @default 0
       */
      jobs: number
    }
    /** SystemSettingPatch */
    SystemSettingPatch: {
      /** Backendversion */
      backendVersion?: string | null
      /** Dbpath */
      dbPath?: string | null
      /** Librarypath */
      libraryPath?: string | null
      /** Logdir */
      logDir?: string | null
      /** Downloaddir */
      downloadDir?: string | null
      /** Backupdir */
      backupDir?: string | null
      /** Importstoragemode */
      importStorageMode?: ('auto' | 'hardlink' | 'copy') | null
      /** Libraryvolumeserial */
      libraryVolumeSerial?: string | null
      /** Libraryavailable */
      libraryAvailable?: boolean | null
      /** Gamebackupkeep */
      gameBackupKeep?: number | null
      /** Gamebackupintervalminutes */
      gameBackupIntervalMinutes?: number | null
    }
    /**
     * Tag
     * @description 标签词条。
     */
    Tag: {
      /** Id */
      id?: number | null
      /** Name */
      name: string
    }
    /**
     * TagList
     * @description 标签词表只读列表。
     */
    TagList: {
      /** Items */
      items: components['schemas']['Tag'][]
    }
    /**
     * TagStats
     * @description 标签词表统计。
     */
    TagStats: {
      /** Items */
      items: components['schemas']['TagUsage'][]
    }
    /**
     * TagUsage
     * @description 标签词表统计项；usage_count 统计全库引用（含回收站/隐私资源）。
     */
    TagUsage: {
      /** Id */
      id: number
      /** Name */
      name: string
      /**
       * Usagecount
       * @default 0
       */
      usageCount: number
    }
    /** TaskListOut */
    TaskListOut: {
      /** Items */
      items?: components['schemas']['TaskOut'][]
    }
    /** TaskOut */
    TaskOut: {
      /** Id */
      id: string
      /** Kind */
      kind: string
      /** Resourceid */
      resourceId?: number | null
      /** Title */
      title: string
      /** State */
      state: string
      /**
       * Done
       * @default 0
       */
      done: number
      /**
       * Total
       * @default 0
       */
      total: number
      /** Percent */
      percent?: number | null
      /** Unit */
      unit?: string | null
      /** Phase */
      phase?: string | null
      /** Message */
      message?: string | null
      /**
       * Failed
       * @default 0
       */
      failed: number
      /**
       * Cancelable
       * @default false
       */
      cancelable: boolean
      /**
       * Cancelrequested
       * @default false
       */
      cancelRequested: boolean
      /**
       * Retryable
       * @default false
       */
      retryable: boolean
      /**
       * Attempts
       * @default 0
       */
      attempts: number
      /** Error */
      error?: string | null
      /** Createdat */
      createdAt?: string | null
      /** Startedat */
      startedAt?: string | null
      /** Finishedat */
      finishedAt?: string | null
    }
    /**
     * TaskSummary
     * @description 进行中任务概览。
     */
    TaskSummary: {
      /**
       * Runningscrapejobs
       * @default 0
       */
      runningScrapeJobs: number
      /**
       * Failedscrapejobs
       * @default 0
       */
      failedScrapeJobs: number
      /**
       * Activedownloads
       * @default 0
       */
      activeDownloads: number
    }
    /** ThumbnailBackfillResult */
    ThumbnailBackfillResult: {
      /**
       * Scanned
       * @default 0
       */
      scanned: number
      /**
       * Repaired
       * @default 0
       */
      repaired: number
      /**
       * Skipped
       * @default 0
       */
      skipped: number
      /**
       * Failed
       * @default 0
       */
      failed: number
    }
    /**
     * TimelineNote
     * @description 时间线备注：全局日期备注，或某条保存时间线备注。
     */
    TimelineNote: {
      /** Id */
      id?: number | null
      /** Scope */
      scope: string
      /** Date */
      date?: string | null
      /** Savedviewid */
      savedViewId?: number | null
      /**
       * Title
       * @default
       */
      title: string
      /** Body */
      body?: string | null
      /** Locationname */
      locationName?: string | null
      /** Createdat */
      createdAt?: string | null
      /** Updatedat */
      updatedAt?: string | null
    }
    /** TimelineNoteList */
    TimelineNoteList: {
      /** Items */
      items?: components['schemas']['TimelineNote'][]
    }
    /** TimelineNoteUpsert */
    TimelineNoteUpsert: {
      /**
       * Title
       * @default
       */
      title: string
      /** Body */
      body?: string | null
      /** Locationname */
      locationName?: string | null
    }
    /**
     * TodoCreate
     * @description 新增待办。
     */
    TodoCreate: {
      /** Content */
      content: string
    }
    /**
     * TodoPatch
     * @description 待办部分更新。
     */
    TodoPatch: {
      /** Content */
      content?: string | null
      /** Done */
      done?: boolean | null
    }
    /** TypeCreditCapabilityOut */
    TypeCreditCapabilityOut: {
      /** Type */
      type: string
      /** Label */
      label: string
      /** Creditgroups */
      creditGroups?: string[]
      /** Defaultcreditrole */
      defaultCreditRole?: string | null
      /** Roles */
      roles?: string[]
    }
    /** VLMPullRequest */
    VLMPullRequest: {
      /** Model */
      model: string
    }
    /** VLMSelectBinaryRequest */
    VLMSelectBinaryRequest: {
      /** Path */
      path: string
    }
    /** VLMSelectRequest */
    VLMSelectRequest: {
      /** Model */
      model: string
    }
    /** ValidationError */
    ValidationError: {
      /** Location */
      loc: (string | number)[]
      /** Message */
      msg: string
      /** Error Type */
      type: string
      /** Input */
      input?: unknown
      /** Context */
      ctx?: Record<string, never>
    }
    /** WatchSettingsPatch */
    WatchSettingsPatch: {
      /** Dirs */
      dirs: {
        [key: string]: string[]
      }
      /** Excludes */
      excludes?: string[] | null
    }
    /** Work */
    Work: {
      /** Id */
      id?: number | null
      /** Name */
      name: string
      /** Description */
      description?: string | null
      /** Createdat */
      createdAt?: string | null
      /** Updatedat */
      updatedAt?: string | null
    }
    /**
     * WorkCatalog
     * @description 站点作品档案（刮削写入）。用户评价在 description，用户评分在 rating。
     */
    WorkCatalog: {
      /** Originaltitle */
      originalTitle?: string | null
      /** Namecn */
      nameCn?: string | null
      /** Date */
      date?: string | null
      /** Platform */
      platform?: string | null
      /** Eps */
      eps?: number | null
      /** Totalepisodes */
      totalEpisodes?: number | null
      /** Sitescore */
      siteScore?: number | null
      /** Infobox */
      infobox?: {
        [key: string]: unknown
      }[]
      /** Aliases */
      aliases?: string[]
      /** Imageurls */
      imageUrls?: string[]
      /** Source */
      source?: string | null
      /** Sourceid */
      sourceId?: string | null
    }
    /** WorkConfigIn */
    WorkConfigIn: {
      /**
       * Status
       * @default active
       */
      status: string
      /**
       * Priority
       * @default medium
       */
      priority: string
      /**
       * Notes
       * @default
       */
      notes: string
      /**
       * Lastpath
       * @default
       */
      lastPath: string
    }
    /** WorkConfigOut */
    WorkConfigOut: {
      /** Resourceid */
      resourceId: number
      /**
       * Status
       * @default active
       */
      status: string
      /**
       * Priority
       * @default medium
       */
      priority: string
      /**
       * Notes
       * @default
       */
      notes: string
      /**
       * Lastpath
       * @default
       */
      lastPath: string
    }
    /** WorkDirectoryCreate */
    WorkDirectoryCreate: {
      /** Path */
      path: string
    }
    /** WorkList */
    WorkList: {
      /** Items */
      items?: components['schemas']['Work'][]
    }
    /** WorkNoteCreate */
    WorkNoteCreate: {
      /**
       * Title
       * @default
       */
      title: string
      /**
       * Content
       * @default
       */
      content: string
    }
    /** WorkTreeEntry */
    WorkTreeEntry: {
      /** Name */
      name: string
      /** Path */
      path: string
      /** Isdir */
      isDir: boolean
      /** Size */
      size?: number | null
      /** Modified */
      modified?: string | null
      /** Children */
      children?: components['schemas']['WorkTreeEntry'][]
    }
    /** WorkTreeOut */
    WorkTreeOut: {
      /** Root */
      root: string
      /** Entries */
      entries?: components['schemas']['WorkTreeEntry'][]
      /**
       * Truncated
       * @default false
       */
      truncated: boolean
    }
  }
  responses: never
  parameters: never
  requestBodies: never
  headers: never
  pathItems: never
}
export type $defs = Record<string, never>
export interface operations {
  health_library_health_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
    }
  }
  health_report_library_health_report_get: {
    parameters: {
      query?: {
        type?: components['schemas']['ResourceType'] | null
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HealthReport']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  health_issues_library_health_issues__key__get: {
    parameters: {
      query?: {
        limit?: number
      }
      header?: never
      path: {
        key: string
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HealthIssue'][]
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  health_fix_library_health_fix_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['HealthFixRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HealthFixResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  reprocess_library_health_reprocess_post: {
    parameters: {
      query?: {
        limit?: number
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ReprocessResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  duplicates_library_health_duplicates_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['DuplicateTitleGroup'][]
        }
      }
    }
  }
  open_folder_library_health_open_folder_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['OpenFolderRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['OpenFolderResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_items_library_bookmarks_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Bookmark'][]
        }
      }
    }
  }
  create_item_library_bookmarks_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['BookmarkInput']
      }
    }
    responses: {
      /** @description Successful Response */
      201: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Bookmark']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_folders_library_bookmarks_folders_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['BookmarkFolderOut'][]
        }
      }
    }
  }
  create_folder_library_bookmarks_folders_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['BookmarkFolderCreate']
      }
    }
    responses: {
      /** @description Successful Response */
      201: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['BookmarkFolderOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  move_folder_library_bookmarks_folders_move_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['BookmarkFolderMove']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['BookmarkFolderResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  move_items_library_bookmarks_move_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['BookmarkMove']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['BookmarkMoveResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  rename_folder_library_bookmarks_folders_rename_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['BookmarkFolderRename']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['BookmarkFolderResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_folder_library_bookmarks_folders_delete_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['BookmarkFolderPath']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['BookmarkFolderResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  bookmark_icon_library_bookmarks__bookmark_id__icon_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        bookmark_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  import_items_library_bookmarks_import_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['BookmarkInput'][]
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['BookmarkImportResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_browser_sources_library_bookmarks_browser_sources_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['BrowserBookmarkSource'][]
        }
      }
    }
  }
  import_browser_source_library_bookmarks_browser_import_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['BrowserBookmarkImport']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['BookmarkImportResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  update_item_library_bookmarks__bookmark_id__put: {
    parameters: {
      query?: never
      header?: never
      path: {
        bookmark_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['BookmarkInput']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Bookmark']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_item_library_bookmarks__bookmark_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        bookmark_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_items_library_bookmarks_batch_delete_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['BookmarkIds']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['BookmarkDeleteResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_comic_library_resources__rid__comic_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  put_comic_progress_library_resources__rid__comic_progress_put: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ComicProgressIn']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_comic_progress_library_resources__rid__comic_progress_delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_comic_bookmarks_library_resources__rid__comic_bookmarks_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ComicBookmarkOut'][]
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  upsert_comic_bookmark_library_resources__rid__comic_bookmarks_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ComicBookmarkIn']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ComicBookmarkOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_comic_chapters_library_resources__rid__comic_chapters_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ComicChapterOut'][]
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  create_comic_chapter_library_resources__rid__comic_chapters_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ComicChapterIn']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ComicChapterOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_comic_chapter_library_resources__rid__comic_chapters__chapter_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
        chapter_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_comic_bookmark_library_resources__rid__comic_bookmarks__bookmark_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
        bookmark_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  patch_comic_bookmark_library_resources__rid__comic_bookmarks__bookmark_id__patch: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
        bookmark_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ComicBookmarkPatchIn']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ComicBookmarkOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  auto_split_comic_chapters_library_resources__rid__comic_chapters_auto_split_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody?: {
      content: {
        'application/json': components['schemas']['ComicAutoSplitIn'] | null
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ComicAutoSplitOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  put_comic_volume_cover_library_resources__rid__comic_volume_covers__volume__put: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
        volume: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ComicVolumeCoverIn']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ComicVolumeCoverOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_comic_volume_cover_library_resources__rid__comic_volume_covers__volume__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
        volume: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_annotations_library_resources__rid__novel_annotations_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AnnotationOut'][]
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  create_annotation_library_resources__rid__novel_annotations_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AnnotationIn']
      }
    }
    responses: {
      /** @description Successful Response */
      201: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AnnotationOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_annotation_library_resources__rid__novel_annotations__aid__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
        aid: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  update_annotation_library_resources__rid__novel_annotations__aid__patch: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
        aid: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AnnotationPatch']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AnnotationOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_pdf_annotations_library_resources__rid__pdf_annotations_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['PdfAnnotationOut'][]
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  create_pdf_annotation_library_resources__rid__pdf_annotations_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['PdfAnnotationIn']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['PdfAnnotationOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_pdf_annotation_library_resources__rid__pdf_annotations__annotation_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
        annotation_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_ocr_engine_library_novel_ocr_engine_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['OcrEngine']
        }
      }
    }
  }
  ocr_novel_library_novel_ocr_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['OcrRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json':
            components['schemas']['OcrResult'] | components['schemas']['OcrStarted']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_ocr_task_library_novel_ocr_tasks__task_id__get: {
    parameters: {
      query?: never
      header?: never
      path: {
        task_id: string
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['OcrTaskOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  retry_ocr_task_library_novel_ocr_tasks__task_id__retry_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        task_id: string
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['OcrTaskOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  overview_library_overview_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
    }
  }
  preview_import_library_imports_preview_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ImportPreviewIn']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ImportPreviewOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  revise_import_library_imports_preview__draft_id__post: {
    parameters: {
      query?: never
      header?: never
      path: {
        draft_id: string
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['PlanRevision']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ImportPreviewOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  create_import_library_imports_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ImportCreate']
      }
    }
    responses: {
      /** @description Successful Response */
      202: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ImportJobCreated']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_import_job_library_imports__job_id__get: {
    parameters: {
      query?: never
      header?: never
      path: {
        job_id: string
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ImportJob']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_resources_library_resources_get: {
    parameters: {
      query?: {
        type?: components['schemas']['ResourceType'] | null
        status?: components['schemas']['ResourceStatus'] | null
        limit?: number
        offset?: number
        afterCreatedAt?: string | null
        afterId?: number | null
        afterKey?: string | null
        q?: string | null
        tagIds?: number[] | null
        categoryId?: number | null
        categoryIds?: number[] | null
        uncategorized?: boolean
        includeCollected?: boolean
        takenDate?: string | null
        untimed?: boolean
        timelineVisible?: boolean | null
        timelineMedia?: boolean
        mapVisible?: boolean | null
        mapOnly?: boolean
        characterIds?: number[] | null
        personIds?: number[] | null
        sort?: components['schemas']['ResourceSortField']
        order?: 'asc' | 'desc'
        private?: boolean
        includeTotal?: boolean
        codec?: string | null
        audioCodec?: string | null
        audioLanguage?: string | null
        minWidth?: number | null
        maxWidth?: number | null
        minHeight?: number | null
        maxHeight?: number | null
        minDuration?: number | null
        maxDuration?: number | null
        minBitrate?: number | null
        maxBitrate?: number | null
        minFps?: number | null
        maxFps?: number | null
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ResourcePage']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  create_resource_library_resources_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['Resource']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Resource']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  batch_resources_library_resources_batch_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ResourceBatchRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ResourceBatchResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  parse_av_metadata_batch_library_resources_av_metadata_batch_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AvMetadataBatchRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ResourceBatchResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_resource_content_library_resources__resource_id__content_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_resource_file_content_library_resources__resource_id__files__file_id__content_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
        file_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_resource_library_resources__resource_id__get: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Resource']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_resource_library_resources__resource_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Resource']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  patch_resource_library_resources__resource_id__patch: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ResourcePatch']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Resource']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  replace_cover_library_resources__resource_id__cover_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['CoverReplace']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Resource']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_subtitles_library_resources__resource_id__subtitles_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['SubtitleItem'][]
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  add_subtitle_library_resources__resource_id__subtitles_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['SubtitleAdd']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Resource']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  parse_av_metadata_library_resources__resource_id__av_metadata_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Resource']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  restore_resource_library_resources__resource_id__restore_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Resource']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  purge_resource_library_resources__resource_id__purge_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: boolean
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  seed_demo_library_seed_demo_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['SeedDemoResult']
        }
      }
    }
  }
  get_progress_library_resources__resource_id__progress_get: {
    parameters: {
      query: {
        fileId: number
      }
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['PlaybackProgressOut'] | null
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  put_progress_library_resources__resource_id__progress_put: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['PlaybackProgressIn']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['PlaybackProgressOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_progress_library_resources__resource_id__progress_delete: {
    parameters: {
      query?: {
        fileId?: number | null
      }
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  resume_library_progress_resume_get: {
    parameters: {
      query?: {
        limit?: number
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ResumePage']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_suggestions_library_import_suggestions_get: {
    parameters: {
      query?: {
        jobId?: string | null
        limit?: number
        offset?: number
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['SuggestionPage']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  suggestions_summary_library_import_suggestions_summary_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['SuggestionSummary']
        }
      }
    }
  }
  read_rules_library_import_suggestions_rules_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ImportRules']
        }
      }
    }
  }
  write_rules_library_import_suggestions_rules_put: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ImportRules']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ImportRules']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_import_settings_library_import_suggestions_settings_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ImportAiSettings']
        }
      }
    }
  }
  update_import_settings_library_import_suggestions_settings_put: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ImportAiSettings']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ImportAiSettings']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  apply_suggestions_library_import_suggestions_apply_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['SuggestionApplyRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['SuggestionApplyResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  reject_suggestions_library_import_suggestions_reject_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['SuggestionRejectRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['SuggestionRejectResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  photo_timeline_library_photos_timeline_get: {
    parameters: {
      query?: {
        scope?: string
        type?: components['schemas']['ResourceType'] | null
        includeAll?: boolean
        year?: number | null
        month?: number | null
        categoryId?: number | null
        categoryIds?: number[] | null
        imageCategoryIds?: number[] | null
        videoCategoryIds?: number[] | null
        imageExcludeCategoryIds?: number[] | null
        videoExcludeCategoryIds?: number[] | null
        tagIds?: number[] | null
        dateFrom?: string | null
        dateTo?: string | null
        includeUntimed?: boolean
        mapVisible?: boolean | null
        mapOnly?: boolean
        minLat?: number | null
        maxLat?: number | null
        minLng?: number | null
        maxLng?: number | null
        characterIds?: number[] | null
        personIds?: number[] | null
        limit?: number | null
        cursor?: string | null
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['PhotoTimeline']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  photo_backfill_library_photos_backfill_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['PhotoBackfillResult']
        }
      }
    }
  }
  photo_thumbnail_backfill_library_photos_backfill_thumbnails_post: {
    parameters: {
      query?: {
        force?: boolean
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ThumbnailBackfillResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  photo_thumbnail_rebuild_library_photos__resource_id__thumbnail_rebuild_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ThumbnailBackfillResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  photo_bursts_library_photos_bursts_get: {
    parameters: {
      query?: {
        /** @description 起始日期（含），YYYY-MM-DD */
        date_from?: string | null
        /** @description 结束日期（含），YYYY-MM-DD */
        date_to?: string | null
        /** @description 最多返回的连拍组数 */
        limit?: number
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['PhotoBurstList']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_collections_library_collections_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CollectionList']
        }
      }
    }
  }
  create_collection_library_collections_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['CollectionCreate']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CollectionOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_collection_library_collections__collection_id__get: {
    parameters: {
      query?: never
      header?: never
      path: {
        collection_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CollectionOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_collection_library_collections__collection_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        collection_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  patch_collection_library_collections__collection_id__patch: {
    parameters: {
      query?: never
      header?: never
      path: {
        collection_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['CollectionPatch']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CollectionOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  collection_members_library_collections__collection_id__items_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        collection_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown[]
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  add_collection_item_library_collections__collection_id__items_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        collection_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['CollectionAddItem']
      }
    }
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  add_collection_items_library_collections__collection_id__items_batch_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        collection_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['CollectionAddItems']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CollectionAddItemsResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  remove_collection_items_library_collections__collection_id__items_batch_delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        collection_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['CollectionAddItems']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CollectionRemoveItemsResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  remove_collection_item_library_collections__collection_id__items__resource_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        collection_id: number
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  move_collection_item_library_collections__collection_id__items__resource_id__move_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        collection_id: number
        resource_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['CollectionMove']
      }
    }
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  export_collection_library_collections__collection_id__export_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        collection_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['CollectionExportRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CollectionExportResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  collection_export_progress_library_collections__collection_id__export_progress_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        collection_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CollectionExportProgress']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  cancel_collection_export_library_collections__collection_id__export_cancel_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        collection_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CollectionExportProgress']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  collections_of_resource_library_resources__resource_id__collections_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CollectionList']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  watch_revision_library_watch_revision_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
    }
  }
  game_launches_library_games_recent_launches_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['GameLaunchSummary'][]
        }
      }
    }
  }
  work_directory_tree_library_resources__resource_id__tree_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['WorkTreeOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_work_config_library_resources__resource_id__work_config_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['WorkConfigOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  put_work_config_library_resources__resource_id__work_config_put: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['WorkConfigIn']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['WorkConfigOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  create_work_directory_library_work_directories_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['WorkDirectoryCreate']
      }
    }
    responses: {
      /** @description Successful Response */
      201: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Resource']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  create_note_library_resources__resource_id__notes_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['WorkNoteCreate']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Resource']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  remove_note_library_resources__resource_id__notes__note_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
        note_id: string
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Resource']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  create_consumption_library_consumptions_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ConsumptionCreate']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: boolean
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  create_todo_library_resources__resource_id__todos_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['TodoCreate']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Resource']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_todo_library_resources__resource_id__todos__todo_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
        todo_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Resource']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  patch_todo_library_resources__resource_id__todos__todo_id__patch: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
        todo_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['TodoPatch']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Resource']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_categories_library_categories_get: {
    parameters: {
      query: {
        type: components['schemas']['ResourceType']
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CategoryList']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  create_category_library_categories_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['CategoryCreate']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CategoryList']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_category_library_categories__category_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        category_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  patch_category_library_categories__category_id__patch: {
    parameters: {
      query?: never
      header?: never
      path: {
        category_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['CategoryPatch']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CategoryList']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_saved_views_library_saved_views_get: {
    parameters: {
      query?: {
        kind?: string
        scope?: string | null
        type?: components['schemas']['ResourceType'] | null
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['SavedViewList']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  create_saved_view_library_saved_views_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['SavedViewCreate']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['SavedView']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_saved_view_library_saved_views__view_id__get: {
    parameters: {
      query?: never
      header?: never
      path: {
        view_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['SavedView']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_saved_view_library_saved_views__view_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        view_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  patch_saved_view_library_saved_views__view_id__patch: {
    parameters: {
      query?: never
      header?: never
      path: {
        view_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['SavedViewPatch']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['SavedView']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  home_library_home_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HomeSummary']
        }
      }
    }
  }
  list_tags_library_tags_get: {
    parameters: {
      query?: {
        type?: components['schemas']['ResourceType'] | null
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['TagList']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_tag_stats_library_tags_stats_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['TagStats']
        }
      }
    }
  }
  delete_tag_library_tags__tag_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        tag_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_date_notes_library_timeline_notes_get: {
    parameters: {
      query?: {
        dateFrom?: string | null
        dateTo?: string | null
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['TimelineNoteList']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_date_note_library_timeline_notes_date__date__get: {
    parameters: {
      query?: never
      header?: never
      path: {
        date: string
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['TimelineNote'] | null
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  upsert_date_note_library_timeline_notes_date__date__put: {
    parameters: {
      query?: never
      header?: never
      path: {
        date: string
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['TimelineNoteUpsert']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['TimelineNote']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_date_note_library_timeline_notes_date__date__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        date: string
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_saved_view_note_library_timeline_notes_saved_view__saved_view_id__get: {
    parameters: {
      query?: never
      header?: never
      path: {
        saved_view_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['TimelineNote'] | null
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  upsert_saved_view_note_library_timeline_notes_saved_view__saved_view_id__put: {
    parameters: {
      query?: never
      header?: never
      path: {
        saved_view_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['TimelineNoteUpsert']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['TimelineNote']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_saved_view_note_library_timeline_notes_saved_view__saved_view_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        saved_view_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_characters_library_characters_get: {
    parameters: {
      query?: {
        q?: string | null
        workId?: number | null
        type?: components['schemas']['ResourceType'] | null
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CharacterList']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  create_character_library_characters_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['CharacterCreate']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Character']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_works_library_characters_works_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['WorkList']
        }
      }
    }
  }
  get_character_library_characters__character_id__get: {
    parameters: {
      query?: never
      header?: never
      path: {
        character_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Character']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_character_library_characters__character_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        character_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  patch_character_library_characters__character_id__patch: {
    parameters: {
      query?: never
      header?: never
      path: {
        character_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['CharacterPatch']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Character']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  character_collections_library_characters__character_id__collections_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        character_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Collection'][]
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  merge_character_library_characters__character_id__merge_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        character_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['CharacterMergeRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Character']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_persons_library_persons_get: {
    parameters: {
      query?: {
        q?: string | null
        type?: components['schemas']['ResourceType'] | null
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['PersonList']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  create_person_library_persons_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['PersonCreate']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Person']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_person_library_persons__person_id__get: {
    parameters: {
      query?: never
      header?: never
      path: {
        person_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Person']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_person_library_persons__person_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        person_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  patch_person_library_persons__person_id__patch: {
    parameters: {
      query?: never
      header?: never
      path: {
        person_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['PersonPatch']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Person']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  person_characters_library_persons__person_id__characters_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        person_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CharacterBrief'][]
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  person_credits_library_persons__person_id__credits_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        person_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  merge_person_library_persons__person_id__merge_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        person_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['PersonMergeRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Person']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_person_profile_library_persons__person_id__profile_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        person_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  save_person_profile_library_persons__person_id__profile_put: {
    parameters: {
      query?: never
      header?: never
      path: {
        person_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['PersonProfileUpdate']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_privacy_state_library_privacy_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['PrivacyState']
        }
      }
    }
  }
  set_privacy_password_library_privacy_password_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['PrivacyPasswordIn']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['PrivacyState']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  unlock_privacy_library_privacy_unlock_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['PrivacyUnlockIn']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['PrivacyState']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  lock_privacy_library_privacy_lock_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['PrivacyState']
        }
      }
    }
  }
  detach_subtitle_library_subtitles__track_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        track_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: boolean
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  backfill_covers_library_resources__resource_id__covers_backfill_post: {
    parameters: {
      query?: {
        force?: boolean
      }
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['BackfillResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  update_episode_cover_library_episodes__episode_id__cover_put: {
    parameters: {
      query?: never
      header?: never
      path: {
        episode_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['EpisodeCoverUpdate']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  organize_existing_audio_library_audio_organize_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioOrganizeResult']
        }
      }
    }
  }
  list_audio_albums_library_audio_albums_get: {
    parameters: {
      query?: {
        q?: string | null
        artistId?: number | null
        limit?: number
        offset?: number
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioAlbumPage']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_audio_album_library_audio_albums__album_id__get: {
    parameters: {
      query?: never
      header?: never
      path: {
        album_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioAlbumDetail']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_audio_artists_library_audio_artists_get: {
    parameters: {
      query?: {
        q?: string | null
        limit?: number
        offset?: number
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioArtistPage']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_audio_artist_library_audio_artists__artist_id__get: {
    parameters: {
      query?: never
      header?: never
      path: {
        artist_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioArtistDetail']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_audio_timeline_library_audio_timeline_get: {
    parameters: {
      query?: {
        limit?: number
        cursor?: string | null
        year?: number | null
        month?: number | null
        artistId?: number | null
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioTimeline']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  patch_audio_track_library_audio_tracks__resource_id__patch: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AudioTrackPatch']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioTrackPatchResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  search_audio_album_library_audio_albums__album_id__scrape_search_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        album_id: number
      }
      cookie?: never
    }
    requestBody?: {
      content: {
        'application/json': components['schemas']['AudioScrapeSearchRequest'] | null
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioScrapeSearchResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  preview_audio_album_library_audio_albums__album_id__scrape_preview_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        album_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AudioScrapePreviewRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioScrapePreview']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  confirm_audio_album_library_audio_albums__album_id__scrape_confirm_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        album_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AudioScrapeConfirmRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioAlbumDetail']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  audio_tracks_library_resources__resource_id__files__file_id__audio_tracks_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
        file_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioTrackItem'][]
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  audio_stream_library_resources__resource_id__files__file_id__audio__index__get: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
        file_id: number
        index: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_audio_album_cover_library_audio_albums__album_id__cover_content_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        album_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  put_audio_album_cover_library_audio_albums__album_id__cover_put: {
    parameters: {
      query?: never
      header?: never
      path: {
        album_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AudioImageSetRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioAlbumDetail']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_audio_album_cover_library_audio_albums__album_id__cover_delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        album_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioAlbumDetail']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_audio_artist_image_library_audio_artists__artist_id__image_content_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        artist_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  put_audio_artist_image_library_audio_artists__artist_id__image_put: {
    parameters: {
      query?: never
      header?: never
      path: {
        artist_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AudioImageSetRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioArtistDetail']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_audio_artist_image_library_audio_artists__artist_id__image_delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        artist_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioArtistDetail']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  search_audio_artist_library_audio_artists__artist_id__scrape_search_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        artist_id: number
      }
      cookie?: never
    }
    requestBody?: {
      content: {
        'application/json': components['schemas']['AudioScrapeSearchRequest'] | null
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioArtistScrapeSearchResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  preview_audio_artist_library_audio_artists__artist_id__scrape_preview_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        artist_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AudioScrapePreviewRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioArtistScrapePreview']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  confirm_audio_artist_library_audio_artists__artist_id__scrape_confirm_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        artist_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AudioArtistScrapeConfirmRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioArtistDetail']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  search_audio_recording_library_audio_tracks__resource_id__scrape_search_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: {
      content: {
        'application/json': components['schemas']['AudioScrapeSearchRequest'] | null
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioRecordingScrapeSearchResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  preview_audio_recording_library_audio_tracks__resource_id__scrape_preview_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AudioScrapePreviewRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioRecordingScrapePreview']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  confirm_audio_recording_library_audio_tracks__resource_id__scrape_confirm_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AudioRecordingScrapeConfirmRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AudioTrack']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  append_episode_library_resources__rid__episodes_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['NewEpisode']
      }
    }
    responses: {
      /** @description Successful Response */
      201: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  remove_episode_library_resources__rid__episodes__eid__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
        eid: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  update_episode_library_resources__rid__episodes__eid__patch: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
        eid: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['EpisodeUpdate']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  replace_episode_file_library_resources__rid__episodes__eid__replace_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
        eid: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ReplaceFile']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  batch_update_episodes_library_resources__rid__episodes_batch_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['BatchUpdate']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  rename_episode_files_library_resources__rid__episodes_rename_files_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['RenameFiles']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  append_extra_library_resources__rid__extras_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['NewExtra']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  remove_extra_library_resources__rid__extras__eid__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
        eid: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  update_extra_library_resources__rid__extras__eid__patch: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
        eid: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ExtraUpdate']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  move_episodes_to_extras_library_resources__rid__episodes_to_extra_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ExtraIds']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_episode_files_library_resources__rid__episodes__eid__files_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
        eid: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['EpisodeFileVersion'][]
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  add_episode_file_library_resources__rid__episodes__eid__files_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
        eid: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AddVersion']
      }
    }
    responses: {
      /** @description Successful Response */
      201: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['EpisodeFileVersion'][]
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  remove_episode_file_library_resources__rid__episodes__eid__files__fid__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
        eid: number
        fid: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['EpisodeFileVersion'][]
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  set_default_episode_file_library_resources__rid__episodes__eid__files__fid__default_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
        eid: number
        fid: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['EpisodeFileVersion'][]
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  merge_seasons_library_resources__rid__seasons_merge_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['SeasonMerge']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  split_season_library_resources__rid__seasons_split_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['SeasonSplit']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  set_person_role_library_resources__rid__persons__pid__patch: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
        pid: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['PersonRoleUpdate']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_authors_library_authors_get: {
    parameters: {
      query?: {
        q?: string | null
        type?: components['schemas']['ResourceType'] | null
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_author_library_authors__name__get: {
    parameters: {
      query?: never
      header?: never
      path: {
        name: string
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_author_profile_library_authors__name__profile_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        name: string
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  save_author_profile_library_authors__name__profile_put: {
    parameters: {
      query?: never
      header?: never
      path: {
        name: string
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AuthorProfileUpdate']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_creator_capabilities_library_creators_capabilities_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CreatorCapabilitiesOut']
        }
      }
    }
  }
  list_creators_library_creators_get: {
    parameters: {
      query?: {
        q?: string | null
        group?: string | null
        role?: string | null
        type?: components['schemas']['ResourceType'] | null
        limit?: number
        offset?: number
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CreatorList']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  create_creator_library_creators_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['CreatorCreate']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CreatorDetail']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_creator_library_creators__creator_id__get: {
    parameters: {
      query?: never
      header?: never
      path: {
        creator_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CreatorDetail']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_creator_library_creators__creator_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        creator_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  update_creator_library_creators__creator_id__patch: {
    parameters: {
      query?: never
      header?: never
      path: {
        creator_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['CreatorUpdate']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CreatorDetail']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  merge_creator_library_creators__creator_id__merge_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        creator_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['CreatorMergeRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['CreatorDetail']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_resource_credits_library_resources__resource_id__credits_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ResourceCreditsOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  put_resource_credits_library_resources__resource_id__credits_put: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ResourceCreditsPut']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ResourceCreditsOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  following_library_following_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
    }
  }
  list_franchises_library_franchises_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['FranchiseList']
        }
      }
    }
  }
  create_franchise_library_franchises_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['FranchiseCreate']
      }
    }
    responses: {
      /** @description Successful Response */
      201: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Franchise']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_franchise_library_franchises__franchise_id__get: {
    parameters: {
      query?: never
      header?: never
      path: {
        franchise_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Franchise']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_franchise_library_franchises__franchise_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        franchise_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  update_franchise_library_franchises__franchise_id__patch: {
    parameters: {
      query?: never
      header?: never
      path: {
        franchise_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['FranchisePatch']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Franchise']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  add_franchise_item_library_franchises__franchise_id__items_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        franchise_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['FranchiseItemCreate']
      }
    }
    responses: {
      /** @description Successful Response */
      201: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['FranchiseItem']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  remove_franchise_item_library_franchises__franchise_id__items__resource_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        franchise_id: number
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  reorder_franchise_items_library_franchises__franchise_id__items_order_patch: {
    parameters: {
      query?: never
      header?: never
      path: {
        franchise_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['FranchiseReorder']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['Franchise']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_lyrics_library_resources__resource_id__lyrics_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['LyricsResponse']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_novel_library_resources__rid__novel_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  save_chapter_library_resources__rid__novel_chapters__index__put: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
        index: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['NovelChapterUpdate']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['NovelChapterOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  reset_chapter_library_resources__rid__novel_chapters__index__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
        index: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['NovelChapterOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  novel_history_library_resources__rid__novel_history_get: {
    parameters: {
      query?: {
        limit?: number
      }
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['NovelEditLogOut'][]
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_rules_library_novel_rules_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['NovelRuleOut'][]
        }
      }
    }
  }
  create_rule_library_novel_rules_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['NovelRuleIn']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['NovelRuleOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_rule_library_novel_rules__rule_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        rule_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: boolean
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  update_rule_library_novel_rules__rule_id__patch: {
    parameters: {
      query?: never
      header?: never
      path: {
        rule_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['NovelRulePatch']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['NovelRuleOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  preview_rules_library_resources__rid__novel_preview_rules_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody?: {
      content: {
        'application/json': components['schemas']['NovelRuleIn'] | null
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['NovelPreviewOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_progress_library_resources__rid__novel_progress_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['NovelProgressOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  save_progress_library_resources__rid__novel_progress_put: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['NovelProgressIn']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['NovelProgressOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  game_stats_library_resources__rid__game_sessions_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['GameStatsOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  start_game_library_resources__rid__game_sessions_post: {
    parameters: {
      query?: {
        source?: string
      }
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['GameSessionOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  heartbeat_library_resources__rid__game_sessions_heartbeat_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['GameSessionOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  stop_game_library_resources__rid__game_sessions_stop_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['GameSessionOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_game_config_library_resources__resource_id__game_config_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['GameConfigOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  put_game_config_library_resources__resource_id__game_config_put: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['GameConfigIn']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['GameConfigOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  launch_game_library_resources__resource_id__game_config_launch_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['GameLaunchResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_game_saves_library_resources__resource_id__game_saves_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['GameSaveBackupList']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  backup_game_saves_library_resources__resource_id__game_saves_backup_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['GameSaveBackupOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  start_game_backup_job_library_resources__resource_id__game_saves_backup_jobs_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['GameBackupJobOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_game_backup_jobs_library_resources__resource_id__game_backup_jobs_get: {
    parameters: {
      query?: {
        limit?: number
      }
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['GameBackupJobList']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_game_backup_job_library_resources__resource_id__game_backup_jobs__job_id__get: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
        job_id: string
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['GameBackupJobOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  cancel_game_backup_job_library_resources__resource_id__game_backup_jobs__job_id__cancel_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
        job_id: string
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['GameBackupJobOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  detect_game_config_library_resources__resource_id__game_config_detect_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['GameDetectionOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  restore_game_save_library_resources__resource_id__game_saves__name__restore_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
        name: string
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['GameRestoreResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_game_save_library_resources__resource_id__game_saves__name__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
        name: string
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['GameBackupDeleted']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  start_game_restore_job_library_resources__resource_id__game_saves__name__restore_jobs_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
        name: string
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['GameBackupJobOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_tasks_tasks_get: {
    parameters: {
      query?: {
        state?: string | null
        active?: boolean
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['TaskListOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  cancel_task_tasks__task_id__cancel_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        task_id: string
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['TaskOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  retry_task_tasks__task_id__retry_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        task_id: string
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['TaskOut']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  library_status_prompts_library_status_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
    }
  }
  export_library_prompts_library_export_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
    }
  }
  import_library_prompts_library_import_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': {
          [key: string]: unknown
        }
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_library_prompts_library_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
    }
  }
  list_saves_prompts_saves_get: {
    parameters: {
      query?: {
        q?: string | null
        tag?: string | null
        favorite?: boolean
        limit?: number
        offset?: number
        summary?: boolean
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  create_save_prompts_saves_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['SaveIn']
      }
    }
    responses: {
      /** @description Successful Response */
      201: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_save_prompts_saves__save_id__get: {
    parameters: {
      query?: never
      header?: never
      path: {
        save_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_save_prompts_saves__save_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        save_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  patch_save_prompts_saves__save_id__patch: {
    parameters: {
      query?: never
      header?: never
      path: {
        save_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['SavePatch']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  copy_save_prompts_saves__save_id__copy_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        save_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      201: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_history_prompts_history_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
    }
  }
  add_history_prompts_history_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['HistoryIn']
      }
    }
    responses: {
      /** @description Successful Response */
      201: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  pin_history_prompts_history__history_id__pin_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        history_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['PinIn']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_custom_tags_prompts_custom_tags_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
    }
  }
  add_custom_tag_prompts_custom_tags_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['CustomTagIn']
      }
    }
    responses: {
      /** @description Successful Response */
      201: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_custom_tag_prompts_custom_tags__item_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        item_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_custom_presets_prompts_custom_presets_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
    }
  }
  add_custom_preset_prompts_custom_presets_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['CustomPresetIn']
      }
    }
    responses: {
      /** @description Successful Response */
      201: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_custom_preset_prompts_custom_presets__item_id__delete: {
    parameters: {
      query?: never
      header?: never
      path: {
        item_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_settings_prompts_settings_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
    }
  }
  put_settings_prompts_settings_put: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': {
          [key: string]: unknown
        }
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  export_saves_prompts_export_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
    }
  }
  import_saves_prompts_import_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': {
          [key: string]: unknown
        }
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  assistant_settings_ai_assistant_settings_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AssistantSettings']
        }
      }
    }
  }
  update_assistant_settings_ai_assistant_settings_put: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AssistantSettingsUpdate']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AssistantSettings']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  assistant_chat_ai_assistant_chat_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AssistantChatRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AssistantReply']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  assistant_stream_ai_assistant_stream_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AssistantChatRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  assistant_history_ai_assistant_history_get: {
    parameters: {
      query?: {
        limit?: number
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AssistantHistoryMessage'][]
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  delete_assistant_history_ai_assistant_history_delete: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AssistantHistoryClearResult']
        }
      }
    }
  }
  inspect_image_ai_images__resource_id__get: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['ImageResult'][]
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  run_image_action_ai_images__resource_id___capability__post: {
    parameters: {
      query?: never
      header?: never
      path: {
        resource_id: number
        capability: 'ocr' | 'vector' | 'caption' | 'tags'
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      202: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AIJob']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_status_ai_status_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AIStatus']
        }
      }
    }
  }
  get_performance_ai_performance_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AIPerformance']
        }
      }
    }
  }
  update_performance_ai_performance_patch: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AIPerformancePatch']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AIPerformance']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  install_model_ai_models_install_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AIJob']
        }
      }
    }
  }
  vlm_runtime_ai_vlm_runtime_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AIVLMRuntime']
        }
      }
    }
  }
  select_ollama_binary_ai_vlm_runtime_select_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['VLMSelectBinaryRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AIVLMRuntime']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  start_ollama_runtime_ai_vlm_runtime_start_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AIVLMRuntime']
        }
      }
    }
  }
  install_anime_tagger_ai_anime_install_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AIJob']
        }
      }
    }
  }
  pull_vlm_ai_vlm_pull_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['VLMPullRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AIJob']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  select_vlm_ai_vlm_select_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['VLMSelectRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AIStatus']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  analyze_ai_analyze_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AIAnalyzeRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AIJob']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  build_index_ai_index_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: {
      content: {
        'application/json': components['schemas']['AIIndexRequest'] | null
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AIJob']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  scan_duplicates_ai_duplicates_scan_post: {
    parameters: {
      query?: {
        distance?: number
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_index_versions_ai_index_versions_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['IndexVersion'][]
        }
      }
    }
  }
  restore_index_version_ai_index_versions__version_id__restore_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        version_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      202: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AIJob']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  start_subtitle_index_ai_subtitles_index_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      202: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AIJob']
        }
      }
    }
  }
  search_subtitles_ai_subtitles_search_get: {
    parameters: {
      query: {
        q: string
        limit?: number
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['SubtitleHit'][]
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  suggestions_ai_suggestions_get: {
    parameters: {
      query?: {
        limit?: number
        offset?: number
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AISuggestionItem'][]
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_jobs_ai_jobs_get: {
    parameters: {
      query?: {
        limit?: number
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AIJob'][]
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  clear_jobs_ai_jobs_delete: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
    }
  }
  get_job_ai_jobs__job_id__get: {
    parameters: {
      query?: never
      header?: never
      path: {
        job_id: string
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AIJob']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  similar_ai_similar_get: {
    parameters: {
      query: {
        resourceId: number
        mode?: string
        limit?: number
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AISimilarResponse']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  fusion_ai_search_fusion_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AIFusionRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AIFusionResponse']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  similar_file_ai_similar_file_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AISimilarFileRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AISimilarResponse']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  feedback_ai_feedback_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['AIFeedbackRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  remove_feedback_ai_feedback_delete: {
    parameters: {
      query: {
        query: string
        resourceId: number
        source?: string
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  search_ai_search_get: {
    parameters: {
      query: {
        q: string
        limit?: number
        minScore?: number
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['AISearchResponse']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  undo_text_scrape_resources__rid__undo_text_post: {
    parameters: {
      query?: {
        season?: number | null
      }
      header?: never
      path: {
        rid: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  health_scrape_health_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
    }
  }
  create_job_scrape_jobs_post: {
    parameters: {
      query?: {
        force?: boolean
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ScrapeJobCreate']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_job_scrape_jobs__job_id__get: {
    parameters: {
      query?: never
      header?: never
      path: {
        job_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  list_candidates_scrape_jobs__job_id__candidates_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        job_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  select_job_candidate_scrape_jobs__job_id__select_post: {
    parameters: {
      query?: never
      header?: never
      path: {
        job_id: number
      }
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ScrapeSelect']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  preview_job_candidate_scrape_jobs__job_id__candidates__candidate_id__preview_get: {
    parameters: {
      query?: never
      header?: never
      path: {
        job_id: number
        candidate_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  proxy_image_scrape_proxy_image_get: {
    parameters: {
      query: {
        url: string
      }
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  latest_job_scrape_resources__resource_id__latest_job_get: {
    parameters: {
      query?: {
        season?: number | null
      }
      header?: never
      path: {
        resource_id: number
      }
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_settings_settings__get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
    }
  }
  get_settings_settings_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
    }
  }
  patch_scrape_settings_settings_scrape_patch: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ScrapeSettingsPatch']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  patch_consume_settings_settings_consume_patch: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ConsumeSettingsPatch']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  post_backup_settings_backup_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
    }
  }
  post_backup_full_settings_backup_full_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
    }
  }
  post_restore_prepare_settings_restore_prepare_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['RestorePrepareRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['RestorePrepareResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  pathc_settings_settings_system_patch: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['SystemSettingPatch']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  post_relocate_settings_relocate_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['RelocateRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['RelocateResult']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  get_relocate_status_settings_relocate_status_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['RelocateStatusOut']
        }
      }
    }
  }
  post_release_relocation_settings_relocate_release_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ReleaseRelocationRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown
        }
        content?: never
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  patch_network_settings_settings_network_patch: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['NetworkSettingsPatch']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  export_settings_file_settings_export_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['SettingsExport']
        }
      }
    }
  }
  export_settings_with_credentials_settings_export_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['SettingsExportRequest']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['SettingsExport']
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  import_settings_file_settings_import_post: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['SettingsImport']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  patch_watch_settings_settings_watch_patch: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['WatchSettingsPatch']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  patch_parse_settings_settings_parse_patch: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody: {
      content: {
        'application/json': components['schemas']['ParseRulesPatch']
      }
    }
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': unknown
        }
      }
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': components['schemas']['HTTPValidationError']
        }
      }
    }
  }
  health_health_get: {
    parameters: {
      query?: never
      header?: never
      path?: never
      cookie?: never
    }
    requestBody?: never
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown
        }
        content: {
          'application/json': {
            [key: string]: unknown
          }
        }
      }
    }
  }
}
