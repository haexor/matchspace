// The shader of a figure of Gaussian splats (3D Gaussian Splatting, Kerbl et al. 2023): each splat is moved by its bones, its covariance is
// projected into the picture and drawn as a quad with a Gaussian falloff. Colours are display colours, so nothing converts them.
import * as THREE from 'three'

/** Splats per row of the data textures. */
export const ROW = 2048

const vertexShader = /* glsl */`precision highp float;
precision highp int;
precision highp usampler2D;
precision highp sampler2D;
uniform mat4 viewMatrix, projectionMatrix;
uniform vec2 viewport;
uniform usampler2D placeAndColour, boneAndWeight;
uniform sampler2D covariance, bones;
in vec2 position;
in uint order;
out vec4 colour;
out vec2 offset;

vec4 bytes(uint x) { return vec4(x & 255u, (x >> 8) & 255u, (x >> 16) & 255u, x >> 24) / 255.; }
vec3 halfOf(int k) { return texelFetch(covariance, ivec2(k % ${ROW}, k / ${ROW}), 0).xyz; }
const vec4 NOWHERE = vec4(2);

void main() {
  int i = int(order);
  ivec2 at = ivec2(i % ${ROW}, i / ${ROW});
  uvec4 own = texelFetch(placeAndColour, at, 0);
  uvec2 bound = texelFetch(boneAndWeight, at, 0).rg;
  vec4 weight = bytes(bound.g);
  weight /= weight.x + weight.y + weight.z + weight.w;
  vec4 X = vec4(0), Y = vec4(0), Z = vec4(0);
  for (int j = 0; j < 4; j++) {
    int bone = int((bound.r >> (8 * j)) & 255u);
    X += weight[j] * texelFetch(bones, ivec2(0, bone), 0);
    Y += weight[j] * texelFetch(bones, ivec2(1, bone), 0);
    Z += weight[j] * texelFetch(bones, ivec2(2, bone), 0);
  }
  vec4 p = vec4(uintBitsToFloat(own.xyz), 1);
  vec4 seen = viewMatrix * vec4(dot(X, p), dot(Y, p), dot(Z, p), 1);
  float z = -seen.z;
  if (z < .1) { gl_Position = NOWHERE; return; }

  vec3 a = halfOf(i * 2), b = halfOf(i * 2 + 1);
  mat3 turn = mat3(viewMatrix) * transpose(mat3(X.xyz, Y.xyz, Z.xyz));
  mat3 spread = turn * mat3(a, vec3(a.y, b.xy), vec3(a.z, b.yz)) * 1e-4 * transpose(turn);
  vec2 focal = vec2(projectionMatrix[0][0], projectionMatrix[1][1]) * viewport * .5;
  mat3x2 toPixels = mat3x2(focal.x / z, 0, 0, focal.y / z, focal.x * seen.x / (z * z), focal.y * seen.y / (z * z));
  mat2 K = toPixels * spread * transpose(toPixels);

  // every splat covers about a pixel at least and gets fainter instead of smaller (Mip-Splatting, Yu et al. 2024)
  float xx = K[0][0] + .3, yy = K[1][1] + .3, xy = K[0][1];
  float middle = .5 * (xx + yy), radius = sqrt(max(.25 * (xx - yy) * (xx - yy) + xy * xy, 1e-9));
  float longer = middle + radius, shorter = max(middle - radius, .05);
  vec2 axis = abs(xy) < 1e-6 ? (xx >= yy ? vec2(1, 0) : vec2(0, 1)) : normalize(vec2(xy, longer - xx));
  colour = bytes(own.w);
  colour.a *= sqrt(max(K[0][0] * K[1][1] - xy * xy, 0.) / max(xx * yy - xy * xy, 1e-9));
  if (colour.a < .004) { gl_Position = NOWHERE; return; }

  offset = position * min(sqrt(2. * log(max(colour.a * 255., 1.01))), 3.);
  vec2 pixels = axis * offset.x * sqrt(longer) + vec2(-axis.y, axis.x) * offset.y * sqrt(shorter);
  gl_Position = projectionMatrix * seen;
  gl_Position.xy += pixels * 2. / viewport * gl_Position.w;
}`

const fragmentShader = /* glsl */`precision highp float;
uniform float light;
in vec4 colour;
in vec2 offset;
out vec4 result;
void main() {
  float a = colour.a * exp(-.5 * dot(offset, offset));
  if (a < .0039) discard;
  result = vec4(colour.rgb * a * light, a);
}`

export function splatMaterial(viewport: THREE.Vector2, bones: THREE.Texture, light: number): THREE.RawShaderMaterial {
  return new THREE.RawShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader,
    fragmentShader,
    uniforms: {
      viewport: { value: viewport },
      light: { value: light },
      bones: { value: bones },
      placeAndColour: { value: null },
      boneAndWeight: { value: null },
      covariance: { value: null },
    },
    transparent: true,
    depthWrite: false,
    premultipliedAlpha: true,
    blending: THREE.CustomBlending,
    blendSrc: THREE.OneFactor,
    blendDst: THREE.OneMinusSrcAlphaFactor,
    blendSrcAlpha: THREE.OneFactor,
    blendDstAlpha: THREE.OneMinusSrcAlphaFactor,
  })
}
