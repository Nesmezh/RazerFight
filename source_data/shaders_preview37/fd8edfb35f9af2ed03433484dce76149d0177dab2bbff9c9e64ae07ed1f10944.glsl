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
bool u_xlatb0;
vec2 u_xlat1;
mediump vec4 u_xlat16_1;
bvec2 u_xlatb1;
vec4 u_xlat2;
mediump float u_xlat16_2;
mediump float u_xlat16_3;
vec2 u_xlat4;
lowp vec3 u_xlat10_4;
mediump float u_xlat16_7;
vec2 u_xlat8;
bvec2 u_xlatb8;
float unity_roundEven(float x) { float y = floor(x + 0.5); return (y - x == 0.5) ? floor(0.5*y) * 2.0 : y; }
vec2 unity_roundEven(vec2 a) { a.x = unity_roundEven(a.x); a.y = unity_roundEven(a.y); return a; }
vec3 unity_roundEven(vec3 a) { a.x = unity_roundEven(a.x); a.y = unity_roundEven(a.y); a.z = unity_roundEven(a.z); return a; }
vec4 unity_roundEven(vec4 a) { a.x = unity_roundEven(a.x); a.y = unity_roundEven(a.y); a.z = unity_roundEven(a.z); a.w = unity_roundEven(a.w); return a; }

void main()
{
    u_xlat0.xy = vs_TEXCOORD3.xy + (-_SoftMask_Rect.xy);
    u_xlat8.xy = (-_SoftMask_Rect.xy) + _SoftMask_Rect.zw;
    u_xlat0.xy = u_xlat0.xy / u_xlat8.xy;
    u_xlatb8.xy = notEqual(u_xlat8.xyxy, vec4(0.0, 0.0, 0.0, 0.0)).xy;
    u_xlat0.x = u_xlatb8.x ? u_xlat0.x : 0.0;
    u_xlat0.y = u_xlatb8.y ? u_xlat0.y : 0.0;
;
    u_xlat8.xy = (-_SoftMask_UVRect.xy) + _SoftMask_UVRect.zw;
    u_xlat0.xy = u_xlat0.xy * u_xlat8.xy + _SoftMask_UVRect.xy;
    u_xlat10_0 = texture2D(_SoftMask, u_xlat0.xy);
    u_xlat0 = u_xlat10_0 * _SoftMask_ChannelWeights;
    u_xlat0.x = dot(u_xlat0, vec4(1.0, 1.0, 1.0, 1.0));
    u_xlat4.x = (-u_xlat0.x) + 1.0;
    u_xlat0.x = (_SoftMask_InvertMask != 0) ? u_xlat4.x : u_xlat0.x;
    u_xlat4.xy = (int(_SoftMask_InvertOutsides) != 0) ? vec2(1.0, -1.0) : vec2(0.0, -0.0);
    u_xlat0.x = u_xlat4.y + u_xlat0.x;
    u_xlatb8.xy = greaterThanEqual(vs_TEXCOORD3.xyxy, _SoftMask_Rect.xyxy).xy;
    u_xlat8.x = u_xlatb8.x ? float(1.0) : 0.0;
    u_xlat8.y = u_xlatb8.y ? float(1.0) : 0.0;
;
    u_xlatb1.xy = greaterThanEqual(_SoftMask_Rect.zwzz, vs_TEXCOORD3.xyxx).xy;
    u_xlat1.x = u_xlatb1.x ? float(1.0) : 0.0;
    u_xlat1.y = u_xlatb1.y ? float(1.0) : 0.0;
;
    u_xlat8.xy = u_xlat8.xy * u_xlat1.xy;
    u_xlat8.x = u_xlat8.y * u_xlat8.x;
    u_xlat0.x = u_xlat8.x * u_xlat0.x + u_xlat4.x;
    u_xlat16_2 = vs_COLOR0.w * 255.0;
    u_xlat16_2 = unity_roundEven(u_xlat16_2);
    u_xlat16_1.w = u_xlat16_2 * 0.00392156886;
    u_xlat10_4.xyz = texture2D(_MainTex, vs_TEXCOORD0.xy).xyz;
    u_xlat2.xyz = u_xlat10_4.xyz + _TextureSampleAdd.xyz;
    u_xlat10_4.x = texture2D(_AlphaTex, vs_TEXCOORD0.xy).x;
    u_xlat2.w = u_xlat10_4.x + _TextureSampleAdd.w;
    u_xlat16_1.xyz = vs_COLOR0.xyz;
    u_xlat16_1 = u_xlat16_1 * u_xlat2;
    u_xlat0.x = u_xlat0.x * u_xlat16_1.w;
    u_xlat4.xy = (-_ClipRect.xy) + _ClipRect.zw;
    u_xlat4.xy = u_xlat4.xy + -abs(vs_TEXCOORD2.xy);
    u_xlat4.xy = u_xlat4.xy * vs_TEXCOORD2.zw;
    u_xlat4.xy = clamp(u_xlat4.xy, 0.0, 1.0);
    u_xlat16_3 = u_xlat4.y * u_xlat4.x;
    u_xlat16_7 = u_xlat0.x * u_xlat16_3 + -0.00100000005;
    u_xlat16_3 = u_xlat0.x * u_xlat16_3;
    u_xlatb0 = u_xlat16_7<0.0;
    if(u_xlatb0){discard;}
    SV_Target0.xyz = u_xlat16_1.xyz * vec3(u_xlat16_3);
    SV_Target0.w = u_xlat16_3;
    return;
}

#endif
