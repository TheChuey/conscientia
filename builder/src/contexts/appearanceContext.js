import { createContext, useContext, useEffect, useMemo, useState } from "react"

import { ConfigProvider, theme as antdTheme } from "antd"

const SAVED_THEME = "conscientia-theme"
const SAVED_TEXT_SIZE = "conscientia-text-size"

export const TEXT_SIZES = [85, 100, 115, 130, 150] // percent of the normal size
const NORMAL_SIZE = 100

const AppearanceContext = createContext(null)

/**
 * @returns {{dark: boolean, setDark: (dark: boolean) => void, textSize: number, setTextSize: (percent: number) => void}}
 */
export const useAppearance = () => useContext(AppearanceContext)

const themeFor = (dark) => ({algorithm: dark ? antdTheme.darkAlgorithm : antdTheme.defaultAlgorithm})

/**
 * night mode, and the text size of the side panels. Both are remembered in the browser.
 * The colors of each mode are in styles/index.css.
 */
export function AppearanceProvider({children}){

    const [dark, setDark] = useState(() => localStorage.getItem(SAVED_THEME) === "dark")
    const [textSize, setTextSize] = useState(() => {
        const saved = Number(localStorage.getItem(SAVED_TEXT_SIZE))
        return TEXT_SIZES.includes(saved) ? saved : NORMAL_SIZE
    })

    useEffect(() => {
        localStorage.setItem(SAVED_THEME, dark ? "dark" : "light")
        document.documentElement.dataset.theme = dark ? "dark" : "light"
        // Modal.confirm() and message.success() are drawn outside of the provider below
        ConfigProvider.config({holderRender: (content) => <ConfigProvider theme={themeFor(dark)}>{content}</ConfigProvider>})
    }, [dark])

    useEffect(() => {
        localStorage.setItem(SAVED_TEXT_SIZE, textSize)
        document.documentElement.style.setProperty("--pane-zoom", textSize / 100)
    }, [textSize])

    const appearance = useMemo(() => ({dark, setDark, textSize, setTextSize}), [dark, textSize])

    return (
        <AppearanceContext.Provider value={appearance}>
            <ConfigProvider theme={themeFor(dark)}>{children}</ConfigProvider>
        </AppearanceContext.Provider>
    )
}
