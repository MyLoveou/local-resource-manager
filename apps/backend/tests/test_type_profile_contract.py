"""前后端类型档案契约（F-06/F-13）。

后端 `type_profile.py` 与前端 `libraryTypes.ts` 各自维护 11 类档案；这里逐类逐字段
对比，任一侧改了字段另一侧没跟上就会失败。`consumeKind` 是界面展示/分发枚举，
和后端 `consume_kind` 的领域含义不同（小说/漫画：前端 shell-open、后端 embedded），
不参与字段对比，由单独的用例锁住这个有意差异。
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path
from typing import Any

from app.library.domain.models import ResourceType
from app.library.domain.credits import (
    CREDIT_ROLES,
    GROUP_KEYS,
    ROLE_BY_KEY,
    roles_in_group,
)
from app.library.domain.type_profile import (
    TYPE_PROFILES,
    credit_role_groups,
    default_credit_role,
    profile_for,
    roles_for_type,
    types_supporting_group,
)

ROOT = Path(__file__).resolve().parents[3]
DOMAIN = ROOT / 'apps' / 'desktop' / 'src' / 'renderer' / 'src' / 'domain'
LIBRARY_TYPES = DOMAIN / 'libraryTypes.ts'
CAPABILITIES = DOMAIN / 'capabilities.ts'


def _skip_literal(text: str, index: int) -> int:
    quote = text[index]
    index += 1
    while index < len(text):
        if text[index] == '\\':
            index += 2
            continue
        if text[index] == quote:
            return index + 1
        index += 1
    raise ValueError('unterminated string literal')


def _skip_comment(text: str, index: int) -> int:
    if text.startswith('//', index):
        end = text.find('\n', index)
        return len(text) if end == -1 else end + 1
    end = text.find('*/', index + 2)
    if end == -1:
        raise ValueError('unterminated comment')
    return end + 2


def _matching(text: str, start: int, open_ch: str, close_ch: str) -> int:
    assert text[start] == open_ch
    depth = 0
    index = start
    while index < len(text):
        char = text[index]
        if char in "'\"`":
            index = _skip_literal(text, index)
            continue
        if text.startswith('//', index) or text.startswith('/*', index):
            index = _skip_comment(text, index)
            continue
        if char == open_ch:
            depth += 1
        elif char == close_ch:
            depth -= 1
            if depth == 0:
                return index
        index += 1
    raise ValueError(f'unmatched {open_ch} at {start}')


def _split_top(text: str, separator: str = ',') -> list[str]:
    """按顶层分隔符切分（括号内/字符串/注释里的分隔符不算）。"""
    parts: list[str] = []
    depth = 0
    start = 0
    index = 0
    while index < len(text):
        char = text[index]
        if char in "'\"`":
            index = _skip_literal(text, index)
            continue
        if text.startswith('//', index) or text.startswith('/*', index):
            index = _skip_comment(text, index)
            continue
        if char in '([{':
            depth += 1
        elif char in ')]}':
            depth -= 1
        elif char == separator and depth == 0:
            parts.append(text[start:index].strip())
            start = index + 1
        index += 1
    tail = text[start:].strip()
    if tail:
        parts.append(tail)
    return parts


def _unquote(expr: str) -> str:
    expr = expr.strip()
    if len(expr) < 2 or expr[0] not in "'\"" or expr[-1] != expr[0]:
        raise ValueError(f'not a simple string literal: {expr!r}')
    return expr[1:-1]


class _FrontProfiles:
    """从 libraryTypes.ts 源码里解析出 11 条档案（只支持本文件用到的字面量写法）。"""

    def __init__(self, source: str) -> None:
        self.source = source
        self.consts: dict[str, str] = {}
        for match in re.finditer(r'export const (\w+)(?::[^=\n]+)? = ', source):
            name = match.group(1)
            bracket = source.find('[', match.end())
            if bracket == -1 or source[match.end() : bracket].strip():
                continue
            end = _matching(source, bracket, '[', ']')
            self.consts[name] = source[bracket + 1 : end]
        self._resolved: dict[str, list[str]] = {}

    def _eval_array(self, expr: str) -> list[str]:
        expr = expr.strip()
        if not expr.startswith('['):
            raise ValueError(f'expected array literal: {expr[:60]!r}')
        end = _matching(expr, 0, '[', ']')
        out: list[str] = []
        for item in _split_top(expr[1:end]):
            if not item:
                continue
            if item.startswith('...'):
                ref = item[3:].strip()
                if ref.startswith('['):
                    out.extend(self._eval_array(ref))
                else:
                    out.extend(self._resolve_const(ref))
            elif item.startswith('['):
                out.extend(self._eval_array(item))
            else:
                out.append(_unquote(item))
        return out

    def _resolve_const(self, name: str) -> list[str]:
        if name not in self._resolved:
            if name not in self.consts:
                raise ValueError(f'unknown array constant: {name}')
            self._resolved[name] = self._eval_array('[' + self.consts[name] + ']')
        return self._resolved[name]

    def _value(self, expr: str) -> Any:
        expr = expr.strip()
        if expr.startswith("'") or expr.startswith('"'):
            return _unquote(expr)
        if expr == 'true':
            return True
        if expr == 'false':
            return False
        if expr.startswith('['):
            return self._eval_array(expr)
        if expr.startswith('SourceKind.'):
            return expr.split('.', 1)[1].lower()
        if expr in self.consts:
            return self._resolve_const(expr)
        if expr.startswith('t('):
            return None
        raise ValueError(f'unsupported value expression: {expr[:60]!r}')

    def profiles(self) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        for item in _split_top(self.consts['TYPE_PROFILES']):
            assert item.startswith('{') and item.endswith('}'), item[:60]
            props: dict[str, Any] = {}
            for entry in _split_top(item[1:-1]):
                match = re.match(r'^(\w+)\s*:\s*(.*)$', entry, re.S)
                if match is None:
                    raise ValueError(f'cannot parse property: {entry[:80]!r}')
                props[match.group(1)] = self._value(match.group(2))
            out[str(props['type'])] = props
        return out


def _front_profiles() -> dict[str, dict[str, Any]]:
    return _FrontProfiles(LIBRARY_TYPES.read_text(encoding='utf-8')).profiles()


def _ts_const(name: str, path: Path) -> str:
    """取 ``export const NAME ... = { ... }`` 的对象体（到配对的 ``}``）。"""
    source = path.read_text(encoding='utf-8')
    match = re.search(rf'export const {name}\b[^=]*= ', source)
    if match is None:
        raise AssertionError(f'{name} not found in {path}')
    start = source.index('{', match.end())
    end = _matching(source, start, '{', '}')
    return source[start + 1 : end]


class TypeProfileContractTests(unittest.TestCase):
    def test_all_eleven_types_are_present_on_both_sides(self) -> None:
        front = _front_profiles()
        self.assertEqual(len(front), 11)
        backend = {profile.type.value: profile for profile in TYPE_PROFILES}
        self.assertEqual(set(front), set(backend))
        self.assertEqual(len(backend), 11)
        self.assertTrue(all(profile.enabled for profile in TYPE_PROFILES))
        self.assertEqual(
            {t.value for t in ResourceType if t.value != 'work_directory'},
            set(front) - {'work_directory'},
        )

    def test_library_types_match_backend_type_profile_field_by_field(self) -> None:
        front = _front_profiles()
        for profile in TYPE_PROFILES:
            type_ = profile.type.value
            with self.subTest(type=type_):
                other = front[type_]
                self.assertEqual(profile.route_path, other['routePath'])
                self.assertEqual(profile.route_icon, other['routeIcon'])
                self.assertEqual(profile.ingest_kind, other['ingestKind'])
                self.assertEqual(profile.default_source, other['defaultSource'])
                self.assertEqual(profile.default_storage, other['defaultStorage'])
                self.assertEqual(set(profile.allowed_storage), set(other['allowedStorage']))
                self.assertEqual(
                    {ext.lstrip('.') for ext in profile.extensions},
                    set(other['extensions']),
                    f'{type_} extensions drift',
                )
                self.assertEqual(profile.cover_fallback, other['coverFallback'])
                self.assertEqual(profile.allows_file_source, other['allowsFileSource'])
                self.assertEqual(profile.allows_user_cover, other['allowsUserCover'])
                self.assertEqual(set(profile.search_keys), set(other.get('searchKeys') or []))
                self.assertEqual(set(profile.sort_keys), set(other.get('sortKeys') or []))
                self.assertEqual(set(profile.credit_groups), set(other['creditGroups']))
                self.assertEqual(profile.default_credit_role or '', other['defaultCreditRole'])

    def test_credit_role_groups_are_declared_per_type_on_both_sides(self) -> None:
        front = _front_profiles()
        self.assertTrue(all(group in GROUP_KEYS for group in GROUP_KEYS))
        self.assertEqual(set(ROLE_BY_KEY), {role.key for role in CREDIT_ROLES})
        for profile in TYPE_PROFILES:
            with self.subTest(type=profile.type.value):
                self.assertLessEqual(set(profile.credit_groups), set(GROUP_KEYS))
                expected_roles = {
                    role.key
                    for role in CREDIT_ROLES
                    if role.group in profile.credit_groups
                }
                self.assertEqual(set(roles_for_type(profile.type)), expected_roles)
                self.assertEqual(credit_role_groups(profile.type), profile.credit_groups)
                self.assertEqual(
                    set(front[profile.type.value]['creditGroups']), set(profile.credit_groups)
                )
                default_role = default_credit_role(profile.type)
                if default_role is not None:
                    self.assertIn(default_role, expected_roles)
        # 作者页类型筛选由 authorship 能力组生成：audio 不支持创作署名。
        authorship = {t.value for t in types_supporting_group('authorship')}
        self.assertIn('image', authorship)
        self.assertNotIn('audio', authorship)
        self.assertEqual(authorship, {key for key, item in front.items() if 'authorship' in item['creditGroups']})
        self.assertNotIn('author', set(roles_for_type('audio')))
        self.assertIn('album_artist', set(roles_in_group('music')))
        authors_api = (
            ROOT / 'apps' / 'backend' / 'app' / 'library' / 'api' / 'authors.py'
        ).read_text(encoding='utf-8')
        authors_view = (
            ROOT / 'apps' / 'desktop' / 'src' / 'renderer' / 'src' / 'views' / 'Authors' / 'index.vue'
        ).read_text(encoding='utf-8')
        self.assertNotRegex(authors_api, r"type\s*!==?\s*['\"]audio['\"]")
        self.assertNotRegex(authors_view, r"type\s*!==?\s*['\"]audio['\"]")
        self.assertIn("creditGroups.includes('authorship')", authors_view)

    def test_frontend_consume_kind_is_a_ui_enum_not_backend_consume_kind(self) -> None:
        """批 4 把后端小说/漫画 consume_kind 改为 embedded；前端 shell-open 是展示枚举。"""
        front = _front_profiles()
        for type_ in ('novel', 'comic'):
            profile = profile_for(ResourceType(type_))
            self.assertIsNotNone(profile)
            assert profile is not None
            self.assertEqual(profile.consume_kind, 'embedded')
            self.assertEqual(front[type_]['consumeKind'], 'shell-open')
        # 前端 shell-open 仍要用于信息栏「打开」入口；消费路由另有 DEFAULT_MODE。
        consume_resource = (
            ROOT / 'apps' / 'desktop' / 'src' / 'renderer' / 'src' / 'application' / 'consume' / 'consumeResource.ts'
        ).read_text(encoding='utf-8')
        self.assertIn("novel: 'embedded'", consume_resource)
        self.assertIn("comic: 'embedded'", consume_resource)

    def test_capabilities_cover_every_library_type_and_photo_views_match(self) -> None:
        block = _ts_const('TYPE_CAPABILITIES', CAPABILITIES)
        entries: dict[str, str] = {}
        for entry in _split_top(block):
            match = re.match(r'^(\w+)\s*:\s*(\{.*\})$', entry, re.S)
            if match is None:
                raise ValueError(f'cannot parse capability: {entry[:60]!r}')
            entries[match.group(1)] = match.group(2)
        self.assertEqual(
            set(entries),
            {profile.type.value for profile in TYPE_PROFILES} - {'work_directory'},
        )
        for profile in TYPE_PROFILES:
            if profile.type.value == 'work_directory':
                continue
            with self.subTest(type=profile.type.value):
                has_scope = re.search(r"photoViewScope:\s*'[^']+'", entries[profile.type.value])
                self.assertEqual(
                    bool(has_scope),
                    profile.supports_photo_views,
                    'capabilities.photoViewScope must match type_profile.supports_photo_views',
                )


if __name__ == '__main__':
    unittest.main()
