import type { GlobalThemeOverrides } from 'naive-ui'

const USER_THEME_STYLE_ID = 'sm-user-theme'

function token(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

function tokenPx(name: string, fallback: number): string {
  const value = Number.parseFloat(token(name))
  return `${Number.isFinite(value) ? value : fallback}px`
}

export function applyBuiltinTheme(id: 'default' | 'dark'): void {
  document.getElementById(USER_THEME_STYLE_ID)?.remove()
  document.documentElement.dataset.theme = id
}

export function applyUserThemeCss(css: string): void {
  const prevTheme = document.documentElement.dataset.theme
  const existing = document.getElementById(USER_THEME_STYLE_ID) as HTMLStyleElement | null
  const prevCss = existing?.textContent ?? null
  try {
    document.documentElement.dataset.theme = 'custom'
    let el = existing
    if (!el) {
      el = document.createElement('style')
      el.id = USER_THEME_STYLE_ID
      document.head.appendChild(el)
    }
    el.textContent = css
  } catch (error) {
    if (prevTheme) document.documentElement.dataset.theme = prevTheme
    else delete document.documentElement.dataset.theme
    const el = document.getElementById(USER_THEME_STYLE_ID)
    if (prevCss == null) {
      el?.remove()
    } else if (el) {
      el.textContent = prevCss
    }
    throw error
  }
}

export function readNaiveOverrides(): GlobalThemeOverrides {
  const primary = token('--sm-color-primary')
  const primaryHover = token('--sm-color-primary-hover') || primary
  const primaryPressed = token('--sm-color-primary-pressed') || primary
  const primarySoft = token('--sm-color-primary-soft')
  const accent = token('--sm-color-accent')
  const text = token('--sm-color-text')
  const muted = token('--sm-color-text-muted')
  const page = token('--sm-color-bg-page')
  const surface = token('--sm-color-bg-surface')
  const raised = token('--sm-color-bg-raised')
  const mutedBg = token('--sm-color-bg-muted')
  const border = token('--sm-color-border')
  const borderStrong = token('--sm-color-border-strong')
  const danger = token('--sm-color-danger')
  const warning = token('--sm-color-warning')
  const success = token('--sm-color-success')
  const focusRing = token('--sm-color-focus-ring')
  const popoverShadow = token('--sm-shadow-popover')
  const modalShadow = token('--sm-shadow-modal')
  const radius = tokenPx('--sm-radius-control', 6)
  const radiusSmall = tokenPx('--sm-radius-sm', 4)
  const radiusLarge = tokenPx('--sm-radius-lg', 10)
  const font = '"Segoe UI", "Microsoft YaHei", system-ui, sans-serif'
  return {
    common: {
      fontFamily: font,
      fontSizeMini: '11px',
      fontSizeTiny: '12px',
      fontSizeSmall: '12px',
      fontSizeMedium: '13px',
      fontSizeLarge: '14px',
      fontSizeHuge: '16px',
      heightMini: '22px',
      heightTiny: '26px',
      heightSmall: '30px',
      heightMedium: '34px',
      heightLarge: '38px',
      heightHuge: '42px',
      fontWeightStrong: '600',
      borderRadius: radius,
      borderRadiusSmall: radiusSmall,
      primaryColor: primary,
      primaryColorHover: primaryHover,
      primaryColorPressed: primaryPressed,
      primaryColorSuppl: primaryHover,
      infoColor: accent,
      infoColorHover: accent,
      infoColorPressed: accent,
      successColor: success,
      successColorHover: success,
      successColorPressed: success,
      warningColor: warning,
      warningColorHover: warning,
      warningColorPressed: warning,
      errorColor: danger,
      errorColorHover: danger,
      errorColorPressed: danger,
      textColorBase: text,
      textColor1: text,
      textColor2: text,
      textColor3: muted,
      bodyColor: page,
      cardColor: surface,
      modalColor: raised,
      popoverColor: raised,
      tableColor: surface,
      tableHeaderColor: mutedBg,
      inputColor: raised,
      actionColor: mutedBg,
      borderColor: border,
      dividerColor: border,
    },
    Button: {
      textColor: text,
      textColorHover: primary,
      textColorPressed: primaryPressed,
      textColorFocus: primary,
      color: surfaced(surface, raised),
      colorHover: primarySoft,
      colorPressed: mutedBg,
      colorFocus: primarySoft,
      border: `1px solid ${border}`,
      borderHover: `1px solid ${borderStrong}`,
      borderPressed: `1px solid ${borderStrong}`,
      borderFocus: `1px solid ${primary}`,
      textColorPrimary: '#ffffff',
      textColorHoverPrimary: '#ffffff',
      textColorPressedPrimary: '#ffffff',
      textColorFocusPrimary: '#ffffff',
      colorPrimary: primary,
      colorHoverPrimary: primaryHover,
      colorPressedPrimary: primaryPressed,
      colorFocusPrimary: primaryHover,
      borderPrimary: `1px solid ${primary}`,
      borderHoverPrimary: `1px solid ${primaryHover}`,
      borderPressedPrimary: `1px solid ${primaryPressed}`,
      borderFocusPrimary: `1px solid ${primary}`,
      borderRadiusSmall: radius,
      borderRadiusMedium: radius,
      borderRadiusLarge: radius,
      heightSmall: '28px',
      heightMedium: '32px',
      heightLarge: '36px',
      paddingSmall: '0 10px',
      paddingMedium: '0 14px',
      paddingLarge: '0 18px',
      fontWeight: '500',
      fontWeightStrong: '600',
      rippleColor: primarySoft,
      rippleColorPrimary: 'rgba(255, 255, 255, 0.2)',
    },
    Input: {
      color: raised,
      colorFocus: raised,
      colorDisabled: mutedBg,
      border: `1px solid ${border}`,
      borderHover: `1px solid ${borderStrong}`,
      borderFocus: `1px solid ${primary}`,
      borderDisabled: `1px solid ${border}`,
      boxShadowFocus: `0 0 0 3px ${focusRing}`,
      caretColor: primary,
      textColor: text,
      placeholderColor: muted,
      borderRadius: radius,
      heightSmall: '28px',
      heightMedium: '32px',
      heightLarge: '36px',
      fontSizeSmall: '12px',
      fontSizeMedium: '13px',
      fontSizeLarge: '14px',
    },
    Select: {
      peers: {
        InternalSelection: {
          color: raised,
          colorActive: raised,
          border: `1px solid ${border}`,
          borderHover: `1px solid ${borderStrong}`,
          borderActive: `1px solid ${primary}`,
          borderFocus: `1px solid ${primary}`,
          boxShadowActive: `0 0 0 3px ${focusRing}`,
          boxShadowFocus: `0 0 0 3px ${focusRing}`,
          textColor: text,
          placeholderColor: muted,
          borderRadius: radius,
          heightSmall: '28px',
          heightMedium: '32px',
          heightLarge: '36px',
        },
        InternalSelectMenu: {
          color: raised,
          optionTextColor: text,
          optionTextColorActive: primary,
          optionTextColorPressed: primaryPressed,
          optionColorActive: primarySoft,
          optionColorPending: mutedBg,
          borderRadius: radius,
          optionHeightMedium: '32px',
        },
      },
    },
    Menu: {
      itemHeight: '32px',
      itemFontSize: '13px',
      itemColorHover: primarySoft,
      itemColorActive: primarySoft,
      itemColorActiveHover: primarySoft,
      itemTextColor: text,
      itemTextColorHover: primary,
      itemTextColorActive: primary,
      itemTextColorActiveHover: primaryPressed,
      itemIconColor: muted,
      itemIconColorHover: primary,
      itemIconColorActive: primary,
      itemIconColorActiveHover: primaryPressed,
      groupTextColor: muted,
      borderRadius: radiusSmall,
    },
    Tabs: {
      tabTextColor: muted,
      tabTextColorHover: text,
      tabTextColorActive: text,
      tabFontWeightActive: '600',
      tabFontSizeMedium: '13px',
      tabGapMedium: '18px',
      tabPaddingMedium: '0 0 10px',
      barColor: primary,
    },
    Card: {
      color: surface,
      borderColor: border,
      borderRadius: radiusLarge,
      paddingMedium: '16px',
      titleFontSizeMedium: '14px',
    },
    Modal: {
      color: raised,
      textColor: text,
      borderRadius: radiusLarge,
      titleFontSize: '16px',
      titleTextColor: text,
      boxShadow: modalShadow,
      padding: '20px',
    },
    Popover: {
      color: raised,
      textColor: text,
      borderRadius: radiusLarge,
      boxShadow: popoverShadow,
      padding: '12px',
    },
    Tooltip: {
      color: raised,
      textColor: text,
      borderRadius: radius,
      boxShadow: popoverShadow,
      padding: '6px 10px',
    },
    Tag: {
      heightSmall: '20px',
      borderRadius: radiusSmall,
      color: mutedBg,
      textColor: text,
      border: `1px solid ${border}`,
    },
    Checkbox: {
      sizeSmall: '15px',
      sizeMedium: '16px',
      borderRadius: radiusSmall,
      colorChecked: primary,
      borderChecked: `1px solid ${primary}`,
      borderFocus: `1px solid ${primary}`,
      boxShadowFocus: `0 0 0 3px ${focusRing}`,
      textColor: text,
    },
    Pagination: {
      itemSize: '28px',
      itemBorderRadius: radiusSmall,
      itemTextColorActive: primary,
      itemColorActive: primarySoft,
      itemColorHover: mutedBg,
    },
    Tree: {
      nodeHeight: '30px',
      nodeColorHover: primarySoft,
      nodeColorActive: primarySoft,
      nodeTextColor: text,
      nodeTextColorActive: primary,
    },
    Empty: {
      iconSize: '36px',
      descriptionFontSize: '13px',
      textColor: muted,
    },
    Alert: {
      borderRadius: radius,
      padding: '10px 12px',
      titleFontSize: '13px',
      border: `1px solid ${border}`,
      color: surface,
      textColor: text,
      titleTextColor: text,
    },
  }
}

/**
 * 输入框和按钮在浅色主题下要“白得起来”，但页面本身是暖纸色；
 * 深色主题没有纯白，所以只做一次兜底，不改变色板语义。
 */
function surfaced(surface: string, raised: string): string {
  return surface === raised ? surface : raised
}
