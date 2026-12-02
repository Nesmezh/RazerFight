#ifdef VERTEX
#version 100

uniform 	vec4 _ScreenParams;
uniform 	vec4 hlslcc_mtx4x4unity_ObjectToWorld[4];
uniform 	vec4 hlslcc_mtx4x4glstate_matrix_projection[4];
uniform 	vec4 hlslcc_mtx4x4unity_MatrixVP[4];
uniform 	vec4 hlslcc_mtx4x4_SoftMask_WorldToMask[4];
uniform 	mediump vec4 _Color;
uniform 	vec4 _ClipRect;
uniform 	float _UIMaskSoftnessX;
uniform 	float _UIMaskSoftnessY;
attribute highp vec4 in_POSITION0;
attribute highp vec4 in_COLOR0;
attribute highp vec2 in_TEXCOORD0;
varying mediump vec4 vs_COLOR0;
varying highp vec2 vs_TEXCOORD0;
varying highp vec4 vs_TEXCOORD1;
varying mediump vec4 vs_TEXCOORD2;
varying highp vec4 vs_TEXCOORD3;
vec4 u_xlat0;
vec4 u_xlat1;
void main()
{
    u_xlat0 = in_POSITION0.yyyy * hlslcc_mtx4x4unity_ObjectToWorld[1];
    u_xlat0 = hlslcc_mtx4x4unity_ObjectToWorld[0] * in_POSITION0.xxxx + u_xlat0;
    u_xlat0 = hlslcc_mtx4x4unity_ObjectToWorld[2] * in_POSITION0.zzzz + u_xlat0;
    u_xlat0 = u_xlat0 + hlslcc_mtx4x4unity_ObjectToWorld[3];
    u_xlat1 = u_xlat0.yyyy * hlslcc_mtx4x4unity_MatrixVP[1];
    u_xlat1 = hlslcc_mtx4x4unity_MatrixVP[0] * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = hlslcc_mtx4x4unity_MatrixVP[2] * u_xlat0.zzzz + u_xlat1;
    u_xlat0 = hlslcc_mtx4x4unity_MatrixVP[3] * u_xlat0.wwww + u_xlat1;
    gl_Position = u_xlat0;
    u_xlat1 = in_COLOR0 * _Color;
    vs_COLOR0 = u_xlat1;
    vs_TEXCOORD0.xy = in_TEXCOORD0.xy;
    vs_TEXCOORD1 = in_POSITION0;
    u_xlat0.xy = _ScreenParams.yy * hlslcc_mtx4x4glstate_matrix_projection[1].xy;
    u_xlat0.xy = hlslcc_mtx4x4glstate_matrix_projection[0].xy * _ScreenParams.xx + u_xlat0.xy;
    u_xlat0.xy = u_xlat0.ww / abs(u_xlat0.xy);
    u_xlat0.xy = vec2(_UIMaskSoftnessX, _UIMaskSoftnessY) * vec2(0.25, 0.25) + abs(u_xlat0.xy);
    u_xlat0.zw = vec2(0.25, 0.25) / u_xlat0.xy;
    u_xlat1 = max(_ClipRect, vec4(-2e+10, -2e+10, -2e+10, -2e+10));
    u_xlat1 = min(u_xlat1, vec4(2e+10, 2e+10, 2e+10, 2e+10));
    u_xlat1.xy = in_POSITION0.xy * vec2(2.0, 2.0) + (-u_xlat1.xy);
    u_xlat0.xy = (-u_xlat1.zw) + u_xlat1.xy;
    vs_TEXCOORD2 = u_xlat0;
    u_xlat0 = in_POSITION0.yyyy * hlslcc_mtx4x4_SoftMask_WorldToMask[1];
    u_xlat0 = hlslcc_mtx4x4_SoftMask_WorldToMask[0] * in_POSITION0.xxxx + u_xlat0;
    u_xlat0 = hlslcc_mtx4x4_SoftMask_WorldToMask[2] * in_POSITION0.zzzz + u_xlat0;
    vs_TEXCOORD3 = hlslcc_mtx4x4_SoftMask_WorldToMask[3] * in_POSITION0.wwww + u_xlat0;
    return;
}

#endif
#ifdef FRAGMENT
#version 100

#ifdef GL_FRAGMENT_PRECISION_HIGH
    precision highp float;
#else
    precision mediump float;
#endif
precision highp int;
uniform 	vec4 _SoftMask_Rect;
uniform 	vec4 _SoftMask_UVRect;
uniform 	vec4 _SoftMask_ChannelWeights;
uniform 	vec4 _SoftMask_BorderRect;
uniform 	vec4 _SoftMask_UVBorderRect;
uniform 	vec2 _SoftMask_TileRepeat;
uniform 	int _SoftMask_InvertMask;
uniform 	int _SoftMask_InvertOutsides;
uniform 	mediump vec4 _TextureSampleAdd;
uniform 	vec4 _ClipRect;
uniform lowp sampler2D _MainTex;
uniform lowp sampler2D _AlphaTex;
uniform lowp sampler2D _SoftMask;
varying mediump vec4 vs_COLOR0;
varying highp vec2 vs_TEXCOORD0;
varying mediump vec4 vs_TEXCOORD2;
varying highp vec4 vs_TEXCOORD3;
#define SV_Target0 gl_FragData[0]
vec4 u_xlat0;
lowp vec4 u_xlat10_0;
ivec2 u_xlati0;
bvec4 u_xlatb0;
vec4 u_xlat1;
mediump vec4 u_xlat16_1;
bvec2 u_xlatb1;
vec4 u_xlat2;
vec4 u_xlat3;
mediump float u_xlat16_4;
vec2 u_xlat5;
lowp vec3 u_xlat10_5;
mediump float u_xlat16_9;
vec2 u_xlat10;
bvec2 u_xlatb10;
vec2 u_xlat11;
vec2 u_xlat12;
const int BITWISE_BIT_COUNT = 32;
int op_modi(int x, int y) { return x - y * (x / y); }
ivec2 op_modi(ivec2 a, ivec2 b) { a.x = op_modi(a.x, b.x); a.y = op_modi(a.y, b.y); return a; }
ivec3 op_modi(ivec3 a, ivec3 b) { a.x = op_modi(a.x, b.x); a.y = op_modi(a.y, b.y); a.z = op_modi(a.z, b.z); return a; }
ivec4 op_modi(ivec4 a, ivec4 b) { a.x = op_modi(a.x, b.x); a.y = op_modi(a.y, b.y); a.z = op_modi(a.z, b.z); a.w = op_modi(a.w, b.w); return a; }

int op_or(int a, int b) { int result = 0; int n = 1; for (int i = 0; i < BITWISE_BIT_COUNT; i++) { if ((op_modi(a, 2) != 0) || (op_modi(b, 2) != 0)) { result += n; } a = a / 2; b = b / 2; n = n * 2; if (!(a > 0 || b > 0)) { break; } } return result; }
ivec2 op_or(ivec2 a, ivec2 b) { a.x = op_or(a.x, b.x); a.y = op_or(a.y, b.y); return a; }
ivec3 op_or(ivec3 a, ivec3 b) { a.x = op_or(a.x, b.x); a.y = op_or(a.y, b.y); a.z = op_or(a.z, b.z); return a; }
ivec4 op_or(ivec4 a, ivec4 b) { a.x = op_or(a.x, b.x); a.y = op_or(a.y, b.y); a.z = op_or(a.z, b.z); a.w = op_or(a.w, b.w); return a; }

float unity_roundEven(float x) { float y = floor(x + 0.5); return (y - x == 0.5) ? floor(0.5*y) * 2.0 : y; }
vec2 unity_roundEven(vec2 a) { a.x = unity_roundEven(a.x); a.y = unity_roundEven(a.y); return a; }
vec3 unity_roundEven(vec3 a) { a.x = unity_roundEven(a.x); a.y = unity_roundEven(a.y); a.z = unity_roundEven(a.z); return a; }
vec4 unity_roundEven(vec4 a) { a.x = unity_roundEven(a.x); a.y = unity_roundEven(a.y); a.z = unity_roundEven(a.z); a.w = unity_roundEven(a.w); return a; }

void main()
{
    u_xlatb0 = greaterThanEqual(vs_TEXCOORD3.xyxy, _SoftMask_BorderRect);
    u_xlat1.x = u_xlatb0.x ? float(1.0) : 0.0;
    u_xlat1.y = u_xlatb0.y ? float(1.0) : 0.0;
    u_xlat1.z = u_xlatb0.z ? float(1.0) : 0.0;
    u_xlat1.w = u_xlatb0.w ? float(1.0) : 0.0;
;
    u_xlat2.x = (u_xlatb0.z) ? float(0.0) : u_xlat1.x;
    u_xlat2.y = (u_xlatb0.w) ? float(0.0) : u_xlat1.y;
    u_xlat1.xy = u_xlat1.zw * u_xlat1.xy;
    u_xlati0.xy = op_or((ivec2(u_xlatb0.xy) * -1), (ivec2(u_xlatb0.zw) * -1));
    u_xlat0.x = (u_xlati0.x != 0) ? float(0.0) : float(1.0);
    u_xlat0.y = (u_xlati0.y != 0) ? float(0.0) : float(1.0);
    u_xlat3 = u_xlat2.xyxy * _SoftMask_BorderRect;
    u_xlat10.xy = _SoftMask_BorderRect.xy * u_xlat0.xy + u_xlat3.zw;
    u_xlat11.xy = _SoftMask_Rect.xy * u_xlat0.xy + u_xlat3.xy;
    u_xlat11.xy = _SoftMask_BorderRect.zw * u_xlat1.xy + u_xlat11.xy;
    u_xlat10.xy = _SoftMask_Rect.zw * u_xlat1.xy + u_xlat10.xy;
    u_xlat10.xy = (-u_xlat11.xy) + u_xlat10.xy;
    u_xlat11.xy = (-u_xlat11.xy) + vs_TEXCOORD3.xy;
    u_xlat11.xy = u_xlat11.xy / u_xlat10.xy;
    u_xlat12.xy = u_xlat2.xy * _SoftMask_TileRepeat.xy;
    u_xlat3 = u_xlat2.xyxy * _SoftMask_UVBorderRect;
    u_xlat2.xy = u_xlat11.xy * u_xlat12.xy;
    u_xlat10.xy = u_xlat10.xy * u_xlat12.xy;
    u_xlatb10.xy = notEqual(u_xlat10.xyxy, vec4(0.0, 0.0, 0.0, 0.0)).xy;
    u_xlat2.xy = fract(u_xlat2.xy);
    u_xlat10.x = (u_xlatb10.x) ? u_xlat2.x : u_xlat11.x;
    u_xlat10.y = (u_xlatb10.y) ? u_xlat2.y : u_xlat11.y;
    u_xlat11.xy = _SoftMask_UVBorderRect.xy * u_xlat0.xy + u_xlat3.zw;
    u_xlat0.xy = _SoftMask_UVRect.xy * u_xlat0.xy + u_xlat3.xy;
    u_xlat0.xy = _SoftMask_UVBorderRect.zw * u_xlat1.xy + u_xlat0.xy;
    u_xlat1.xy = _SoftMask_UVRect.zw * u_xlat1.xy + u_xlat11.xy;
    u_xlat1.xy = (-u_xlat0.xy) + u_xlat1.xy;
    u_xlat0.xy = u_xlat10.xy * u_xlat1.xy + u_xlat0.xy;
    u_xlat10_0 = texture2D(_SoftMask, u_xlat0.xy);
    u_xlat0 = u_xlat10_0 * _SoftMask_ChannelWeights;
    u_xlat0.x = dot(u_xlat0, vec4(1.0, 1.0, 1.0, 1.0));
    u_xlat5.x = (-u_xlat0.x) + 1.0;
    u_xlat0.x = (_SoftMask_InvertMask != 0) ? u_xlat5.x : u_xlat0.x;
    u_xlat5.xy = (int(_SoftMask_InvertOutsides) != 0) ? vec2(1.0, -1.0) : vec2(0.0, -0.0);
    u_xlat0.x = u_xlat5.y + u_xlat0.x;
    u_xlatb10.xy = greaterThanEqual(vs_TEXCOORD3.xyxy, _SoftMask_Rect.xyxy).xy;
    u_xlat10.x = u_xlatb10.x ? float(1.0) : 0.0;
    u_xlat10.y = u_xlatb10.y ? float(1.0) : 0.0;
;
    u_xlatb1.xy = greaterThanEqual(_SoftMask_Rect.zwzz, vs_TEXCOORD3.xyxx).xy;
    u_xlat1.x = u_xlatb1.x ? float(1.0) : 0.0;
    u_xlat1.y = u_xlatb1.y ? float(1.0) : 0.0;
;
    u_xlat10.xy = u_xlat10.xy * u_xlat1.xy;
    u_xlat10.x = u_xlat10.y * u_xlat10.x;
    u_xlat0.x = u_xlat10.x * u_xlat0.x + u_xlat5.x;
    u_xlat16_4 = vs_COLOR0.w * 255.0;
    u_xlat16_4 = unity_roundEven(u_xlat16_4);
    u_xlat16_1.w = u_xlat16_4 * 0.00392156886;
    u_xlat10_5.xyz = texture2D(_MainTex, vs_TEXCOORD0.xy).xyz;
    u_xlat2.xyz = u_xlat10_5.xyz + _TextureSampleAdd.xyz;
    u_xlat10_5.x = texture2D(_AlphaTex, vs_TEXCOORD0.xy).x;
    u_xlat2.w = u_xlat10_5.x + _TextureSampleAdd.w;
    u_xlat16_1.xyz = vs_COLOR0.xyz;
    u_xlat16_1 = u_xlat16_1 * u_xlat2;
    u_xlat0.x = u_xlat0.x * u_xlat16_1.w;
    u_xlat5.xy = (-_ClipRect.xy) + _ClipRect.zw;
    u_xlat5.xy = u_xlat5.xy + -abs(vs_TEXCOORD2.xy);
    u_xlat5.xy = u_xlat5.xy * vs_TEXCOORD2.zw;
    u_xlat5.xy = clamp(u_xlat5.xy, 0.0, 1.0);
    u_xlat16_4 = u_xlat5.y * u_xlat5.x;
    u_xlat16_9 = u_xlat0.x * u_xlat16_4 + -0.00100000005;
    u_xlat16_4 = u_xlat0.x * u_xlat16_4;
    u_xlatb0.x = u_xlat16_9<0.0;
    if(u_xlatb0.x){discard;}
    SV_Target0.xyz = u_xlat16_1.xyz * vec3(u_xlat16_4);
    SV_Target0.w = u_xlat16_4;
    return;
}

#endif
