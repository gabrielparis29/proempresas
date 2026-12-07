// Shared Motion (motion/react) presets, so every expand/collapse and sliding-pill animation in
// the app uses the same feel instead of each component inventing its own spring/easing numbers.

// A snappy, slightly bouncy spring for things that should feel directly manipulated: a sliding
// tab/step/boolean-pill indicator, a popped-in list item.
export const springTransition = { type: 'spring', stiffness: 500, damping: 35 }

// A softer spring for larger surfaces (menus, modals) where overshoot would look exaggerated.
export const panelSpring = { type: 'spring', stiffness: 380, damping: 32 }

// height: 'auto' can't be transitioned with a spring (the browser can't interpolate "auto"),
// so every expand/collapse (accordion body, historial detail, account selector list, ciiu
// results) uses this plain eased duration instead.
export const collapseTransition = { duration: 0.2, ease: [0.4, 0, 0.2, 1] }

export const collapseVariants = {
  collapsed: { height: 0, opacity: 0 },
  open: { height: 'auto', opacity: 1 },
}

// A small popover/dropdown appearing just below its trigger (Ciiu search results).
export const popoverVariants = {
  initial: { opacity: 0, y: -4, scale: 0.98 },
  animate: { opacity: 1, y: 0, scale: 1 },
  exit: { opacity: 0, y: -4, scale: 0.98 },
}

// The moment a skeleton placeholder is replaced by its real content, or any other "data just
// arrived" reveal -- a quick, understated fade+rise rather than a hard pop.
export const revealProps = {
  initial: { opacity: 0, y: 6 },
  animate: { opacity: 1, y: 0 },
  transition: { duration: 0.25, ease: [0.4, 0, 0.2, 1] },
}
