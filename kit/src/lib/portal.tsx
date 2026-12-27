import { createContext, useContext } from "react"

/** Drawers, menus and tooltips open inside the kit's own element, so they keep its colors and fonts. */
const PortalRoot = createContext<HTMLElement | null>(null)
export const PortalProvider = PortalRoot.Provider
export const usePortalRoot = () => useContext(PortalRoot)
