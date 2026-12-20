import js from '@eslint/js'
import pluginVue from 'eslint-plugin-vue'
import tseslint from 'typescript-eslint'
import globals from 'globals'
import prettier from 'eslint-plugin-prettier'
import prettierConfig from 'eslint-config-prettier'

export default tseslint.config(
  { ignores: ['out', 'dist', 'node_modules'] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  ...pluginVue.configs['flat/recommended'],
  // 排版交给 Prettier：先关掉 vue 的版式规则，再关掉与 Prettier 冲突的核心规则
  pluginVue.configs['no-layout-rules'],
  prettierConfig,
  {
    plugins: { prettier },
    rules: {
      'prettier/prettier': 'error',
      'arrow-body-style': 'off',
      'prefer-arrow-callback': 'off',
    },
  },
  {
    files: ['**/*.vue'],
    languageOptions: {
      parserOptions: { parser: tseslint.parser },
    },
    rules: {
      '@typescript-eslint/no-unused-vars': 'off',
      'vue/no-unused-vars': 'error',
    },
  },
  {
    // 非组件模块没有 Vue 组件实例，useI18n() 在模块顶层会直接抛错。
    // 渲染进程请从 @/i18n 取 t，主进程请用 src/main/i18n.ts。
    files: ['src/main/**/*.ts', 'src/preload/**/*.ts', 'src/renderer/src/**/*.ts'],
    ignores: ['src/renderer/src/i18n.ts', '**/*.test.ts'],
    rules: {
      'no-restricted-imports': [
        'error',
        {
          paths: [
            {
              name: 'vue-i18n',
              message:
                '非组件模块不能用 useI18n；渲染进程从 @/i18n 导入 t，主进程用 src/main/i18n.ts',
            },
          ],
        },
      ],
    },
  },
  {
    languageOptions: {
      globals: { ...globals.browser, ...globals.node },
    },
  },
  {
    rules: {
      'vue/multi-word-component-names': 'off',
    },
  },
)
