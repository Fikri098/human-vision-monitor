import { useEffect, useState } from "react";
import { AccessibilityInfo } from "react-native";

/** Menghormati preferensi reduced motion dari sistem. */
export function useReducedMotion(): boolean {
  const [aktif, setAktif] = useState(false);

  useEffect(() => {
    let mounted = true;
    AccessibilityInfo.isReduceMotionEnabled().then((nilai) => {
      if (mounted) setAktif(nilai);
    });
    const langganan = AccessibilityInfo.addEventListener(
      "reduceMotionChanged",
      setAktif,
    );
    return () => {
      mounted = false;
      langganan.remove();
    };
  }, []);

  return aktif;
}
