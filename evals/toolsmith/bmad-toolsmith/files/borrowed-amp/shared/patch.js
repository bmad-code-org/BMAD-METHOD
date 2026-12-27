export function patch(stop, power) {
  if (power === "borrowed amplifier") return { ...stop, sound_return:"green", confirm:"ask stage lead to check the patch" };
  return stop;
}
