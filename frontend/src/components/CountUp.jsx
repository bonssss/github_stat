import { useEffect, useRef } from 'react'
import { animate, useReducedMotion } from 'motion/react'
import { formatNumber } from '../lib.js'

export default function CountUp({ value }) {
  const ref = useRef(null)
  const shown = useRef(0)
  const still = useReducedMotion()

  useEffect(() => {
    // Keep the element: stopping the animation fires one last update after React clears the ref.
    const node = ref.current
    if (value == null || still) {
      node.textContent = formatNumber(value)
      return
    }
    const controls = animate(shown.current, value, {
      duration: 0.9,
      ease: 'easeOut',
      onUpdate: (n) => {
        shown.current = n
        node.textContent = formatNumber(Math.round(n))
      },
    })
    return () => controls.stop()
  }, [value, still])

  return <span ref={ref} />
}
