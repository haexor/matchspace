// The GPU that renders the page (022 research R1): a laptop with hybrid graphics may run the browser on the integrated GPU, and a
// frame time only counts for the GPU it was measured on. tools/viewer_shot.py --frame-time reads it from <html data-gpu>.

/** The part of a WebGL context this needs. */
export interface GpuContext {
  getExtension: (name: string) => unknown
  getParameter: (parameter: number) => unknown
}

const RENDERER = 0x1F01                 // gl.RENDERER: masked by most browsers ("WebKit WebGL")
const UNMASKED_RENDERER = 0x9246        // WEBGL_debug_renderer_info.UNMASKED_RENDERER_WEBGL

/** The unmasked renderer string when the browser offers it, else the masked one, else 'unknown'. */
export function gpuName(gl: GpuContext | null): string {
  if (!gl) return 'unknown'
  const named = (value: unknown) => (typeof value === 'string' && value.trim() ? value.trim() : null)
  const unmasked = gl.getExtension('WEBGL_debug_renderer_info') ? named(gl.getParameter(UNMASKED_RENDERER)) : null
  return unmasked ?? named(gl.getParameter(RENDERER)) ?? 'unknown'
}
