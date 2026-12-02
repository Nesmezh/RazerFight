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
uniform 	vec4 _ClipRange0;
uniform 	vec4 _ClipRange1;
uniform 	vec4 _ClipArgs1;
uniform 	vec4 _ClipRange2;
uniform 	vec4 _ClipArgs2;
in highp vec4 in_POSITION0;
in mediump vec4 in_COLOR0;
in highp vec2 in_TEXCOORD0;
out mediump vec4 vs_COLOR0;
out highp vec2 vs_TEXCOORD0;
out highp vec2 vs_TEXCOORD2;
out highp vec4 vs_TEXCOORD1;
vec4 u_xlat0;
vec4 u_xlat1;
vec2 u_xlat4;
void main()
{
    u_xlat0 = in_POSITION0.yyyy * hlslcc_mtx4x4unity_ObjectToWorld[1];
    u_xlat0 = hlslcc_mtx4x4unity_ObjectToWorld[0] * in_POSITION0.xxxx + u_xlat0;
    u_xlat0 = hlslcc_mtx4x4unity_ObjectToWorld[2] * in_POSITION0.zzzz + u_xlat0;
    u_xlat0 = u_xlat0 + hlslcc_mtx4x4unity_ObjectToWorld[3];
    u_xlat1 = u_xlat0.yyyy * hlslcc_mtx4x4unity_MatrixVP[1];
    u_xlat1 = hlslcc_mtx4x4unity_MatrixVP[0] * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = hlslcc_mtx4x4unity_MatrixVP[2] * u_xlat0.zzzz + u_xlat1;
    gl_Position = hlslcc_mtx4x4unity_MatrixVP[3] * u_xlat0.wwww + u_xlat1;
    vs_COLOR0 = in_COLOR0;
    u_xlat0.x = in_POSITION0.y * _ClipArgs2.z;
    u_xlat4.x = in_POSITION0.x * _ClipArgs2.w + (-u_xlat0.x);
    u_xlat4.y = dot(in_POSITION0.xy, _ClipArgs2.zw);
    vs_TEXCOORD2.xy = u_xlat4.xy * _ClipRange2.zw + _ClipRange2.xy;
    vs_TEXCOORD0.xy = in_TEXCOORD0.xy;
    u_xlat0.x = in_POSITION0.y * _ClipArgs1.z;
    u_xlat4.x = in_POSITION0.x * _ClipArgs1.w + (-u_xlat0.x);
    u_xlat4.y = dot(in_POSITION0.xy, _ClipArgs1.zw);
    vs_TEXCOORD1.zw = u_xlat4.xy * _ClipRange1.zw + _ClipRange1.xy;
    vs_TEXCOORD1.xy = in_POSITION0.xy * _ClipRange0.zw + _ClipRange0.xy;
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
uniform 	vec4 _ClipArgs0;
uniform 	vec4 _ClipArgs1;
uniform 	vec4 _ClipArgs2;
UNITY_LOCATION(0) uniform mediump sampler2D _MainTex;
in mediump vec4 vs_COLOR0;
in highp vec2 vs_TEXCOORD0;
in highp vec2 vs_TEXCOORD2;
in highp vec4 vs_TEXCOORD1;
layout(location = 0) out mediump vec4 SV_Target0;
vec4 u_xlat0;
float u_xlat1;
mediump vec4 u_xlat16_1;
vec2 u_xlat2;
void main()
{
    u_xlat0 = -abs(vs_TEXCOORD1) + vec4(1.0, 1.0, 1.0, 1.0);
    u_xlat0.xy = u_xlat0.xy * _ClipArgs0.xy;
    u_xlat0.zw = u_xlat0.zw * _ClipArgs1.xy;
    u_xlat0.xz = min(u_xlat0.yw, u_xlat0.xz);
    u_xlat0.x = min(u_xlat0.z, u_xlat0.x);
    u_xlat2.xy = -abs(vs_TEXCOORD2.xy) + vec2(1.0, 1.0);
    u_xlat2.xy = u_xlat2.xy * _ClipArgs2.xy;
    u_xlat2.x = min(u_xlat2.y, u_xlat2.x);
    u_xlat0.x = min(u_xlat2.x, u_xlat0.x);
    u_xlat0.x = clamp(u_xlat0.x, 0.0, 1.0);
    u_xlat0.x = u_xlat0.x * vs_COLOR0.w;
    u_xlat16_1 = texture(_MainTex, vs_TEXCOORD0.xy);
    u_xlat0.w = u_xlat0.x * u_xlat16_1.w;
    u_xlat1 = dot(u_xlat16_1.xyz, vec3(0.222000003, 0.707000017, 0.0710000023));
    u_xlat0.xyz = vec3(u_xlat1) * vs_COLOR0.xyz;
    SV_Target0 = u_xlat0;
    return;
}

#endif
