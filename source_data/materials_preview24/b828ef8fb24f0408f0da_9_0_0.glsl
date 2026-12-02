#ifdef VERTEX
#version 300 es

#define HLSLCC_ENABLE_UNIFORM_BUFFERS 1
#if HLSLCC_ENABLE_UNIFORM_BUFFERS
#define UNITY_UNIFORM
#else
#define UNITY_UNIFORM uniform
#endif
#define UNITY_SUPPORTS_UNIFORM_LOCATION 1
#if UNITY_SUPPORTS_UNIFORM_LOCATION
#define UNITY_LOCATION(x) layout(location = x)
#define UNITY_BINDING(x) layout(binding = x, std140)
#else
#define UNITY_LOCATION(x)
#define UNITY_BINDING(x) layout(std140)
#endif
uniform 	vec4 hlslcc_mtx4x4unity_ObjectToWorld[4];
uniform 	vec4 hlslcc_mtx4x4unity_MatrixVP[4];
in highp vec4 in_POSITION0;
out highp vec4 vs_TEXCOORD0;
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
    u_xlat0.xy = u_xlat0.ww + u_xlat0.xy;
    vs_TEXCOORD0.zw = u_xlat0.zw;
    vs_TEXCOORD0.xy = u_xlat0.xy * vec2(0.5, 0.5);
    return;
}

#endif
#ifdef FRAGMENT
#version 300 es

precision highp float;
precision highp int;
#define HLSLCC_ENABLE_UNIFORM_BUFFERS 1
#if HLSLCC_ENABLE_UNIFORM_BUFFERS
#define UNITY_UNIFORM
#else
#define UNITY_UNIFORM uniform
#endif
#define UNITY_SUPPORTS_UNIFORM_LOCATION 1
#if UNITY_SUPPORTS_UNIFORM_LOCATION
#define UNITY_LOCATION(x) layout(location = x)
#define UNITY_BINDING(x) layout(binding = x, std140)
#else
#define UNITY_LOCATION(x)
#define UNITY_BINDING(x) layout(std140)
#endif
uniform 	vec4 _GrabTexture_TexelSize;
uniform 	float _Size;
UNITY_LOCATION(0) uniform mediump sampler2D _GrabTexture;
in highp vec4 vs_TEXCOORD0;
layout(location = 0) out mediump vec4 SV_Target0;
vec4 u_xlat0;
mediump vec4 u_xlat16_0;
vec4 u_xlat1;
mediump vec4 u_xlat16_1;
vec4 u_xlat2;
mediump vec4 u_xlat16_2;
vec4 u_xlat3;
mediump vec4 u_xlat16_3;
mediump vec4 u_xlat16_4;
vec2 u_xlat6;
void main()
{
    u_xlat0.yw = vs_TEXCOORD0.yy;
    u_xlat1.x = _GrabTexture_TexelSize.x * _Size;
    u_xlat2 = u_xlat1.xxxx * vec4(3.0, -4.0, -3.0, -2.0) + vs_TEXCOORD0.xxxx;
    u_xlat0.xz = u_xlat2.yz;
    u_xlat0 = u_xlat0 / vs_TEXCOORD0.wwww;
    u_xlat16_3 = texture(_GrabTexture, u_xlat0.zw);
    u_xlat16_0 = texture(_GrabTexture, u_xlat0.xy);
    u_xlat3 = u_xlat16_3 * vec4(0.0900000036, 0.0900000036, 0.0900000036, 0.0900000036);
    u_xlat0 = u_xlat16_0 * vec4(0.0500000007, 0.0500000007, 0.0500000007, 0.0500000007) + u_xlat3;
    u_xlat3.x = u_xlat2.w;
    u_xlat3.yw = vs_TEXCOORD0.yy;
    u_xlat6.xy = u_xlat3.xy / vs_TEXCOORD0.ww;
    u_xlat16_4 = texture(_GrabTexture, u_xlat6.xy);
    u_xlat0 = u_xlat16_4 * vec4(0.119999997, 0.119999997, 0.119999997, 0.119999997) + u_xlat0;
    u_xlat3.z = (-_GrabTexture_TexelSize.x) * _Size + vs_TEXCOORD0.x;
    u_xlat6.xy = u_xlat3.zw / vs_TEXCOORD0.ww;
    u_xlat16_3 = texture(_GrabTexture, u_xlat6.xy);
    u_xlat0 = u_xlat16_3 * vec4(0.150000006, 0.150000006, 0.150000006, 0.150000006) + u_xlat0;
    u_xlat6.xy = vs_TEXCOORD0.xy / vs_TEXCOORD0.ww;
    u_xlat16_3 = texture(_GrabTexture, u_xlat6.xy);
    u_xlat0 = u_xlat16_3 * vec4(0.180000007, 0.180000007, 0.180000007, 0.180000007) + u_xlat0;
    u_xlat3.x = _GrabTexture_TexelSize.x * _Size + vs_TEXCOORD0.x;
    u_xlat3.yw = vs_TEXCOORD0.yy;
    u_xlat6.xy = u_xlat3.xy / vs_TEXCOORD0.ww;
    u_xlat16_4 = texture(_GrabTexture, u_xlat6.xy);
    u_xlat0 = u_xlat16_4 * vec4(0.150000006, 0.150000006, 0.150000006, 0.150000006) + u_xlat0;
    u_xlat3.z = u_xlat1.x * 2.0 + vs_TEXCOORD0.x;
    u_xlat2.z = u_xlat1.x * 4.0 + vs_TEXCOORD0.x;
    u_xlat1.xy = u_xlat3.zw / vs_TEXCOORD0.ww;
    u_xlat16_1 = texture(_GrabTexture, u_xlat1.xy);
    u_xlat0 = u_xlat16_1 * vec4(0.119999997, 0.119999997, 0.119999997, 0.119999997) + u_xlat0;
    u_xlat2.yw = vs_TEXCOORD0.yy;
    u_xlat1 = u_xlat2 / vs_TEXCOORD0.wwww;
    u_xlat16_2 = texture(_GrabTexture, u_xlat1.zw);
    u_xlat16_1 = texture(_GrabTexture, u_xlat1.xy);
    u_xlat0 = u_xlat16_1 * vec4(0.0900000036, 0.0900000036, 0.0900000036, 0.0900000036) + u_xlat0;
    u_xlat0 = u_xlat16_2 * vec4(0.0500000007, 0.0500000007, 0.0500000007, 0.0500000007) + u_xlat0;
    SV_Target0 = u_xlat0;
    return;
}

#endif
