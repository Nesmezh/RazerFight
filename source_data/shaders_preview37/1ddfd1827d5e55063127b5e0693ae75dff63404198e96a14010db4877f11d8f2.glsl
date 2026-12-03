#ifdef VERTEX
#version 100

uniform 	vec4 hlslcc_mtx4x4unity_ObjectToWorld[4];
uniform 	vec4 hlslcc_mtx4x4unity_MatrixVP[4];
uniform 	vec4 _MainTex_ST;
attribute highp vec4 in_POSITION0;
attribute highp vec2 in_TEXCOORD0;
varying highp vec2 vs_TEXCOORD0;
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
    gl_Position = hlslcc_mtx4x4unity_MatrixVP[3] * u_xlat0.wwww + u_xlat1;
    u_xlat0.xy = in_TEXCOORD0.xy * vec2(1.0, -1.0) + vec2(0.0, 1.0);
    vs_TEXCOORD0.xy = u_xlat0.xy * _MainTex_ST.xy + _MainTex_ST.zw;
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
uniform 	vec4 hlslcc_mtx4x4_MatrixColorConversion[4];
uniform lowp sampler2D _MainTex;
uniform lowp sampler2D _SecondTex;
varying highp vec2 vs_TEXCOORD0;
#define SV_Target0 gl_FragData[0]
vec4 u_xlat0;
vec3 u_xlat1;
vec3 u_xlat2;
lowp vec2 u_xlat10_3;
lowp float u_xlat10_13;
void main()
{
    u_xlat0.w = 1.0;
    u_xlat1.x = hlslcc_mtx4x4_MatrixColorConversion[0].x;
    u_xlat1.y = hlslcc_mtx4x4_MatrixColorConversion[1].x;
    u_xlat1.z = hlslcc_mtx4x4_MatrixColorConversion[2].x;
    u_xlat10_13 = texture2D(_MainTex, vs_TEXCOORD0.xy).w;
    u_xlat2.x = u_xlat10_13 + -0.0625;
    u_xlat10_3.xy = texture2D(_SecondTex, vs_TEXCOORD0.xy).xy;
    u_xlat2.yz = u_xlat10_3.xy + vec2(-0.5, -0.5);
    u_xlat0.x = dot(u_xlat1.xyz, u_xlat2.xyz);
    u_xlat1.x = hlslcc_mtx4x4_MatrixColorConversion[0].y;
    u_xlat1.y = hlslcc_mtx4x4_MatrixColorConversion[1].y;
    u_xlat1.z = hlslcc_mtx4x4_MatrixColorConversion[2].y;
    u_xlat0.y = dot(u_xlat1.xyz, u_xlat2.xyz);
    u_xlat1.x = hlslcc_mtx4x4_MatrixColorConversion[0].z;
    u_xlat1.y = hlslcc_mtx4x4_MatrixColorConversion[1].z;
    u_xlat1.z = hlslcc_mtx4x4_MatrixColorConversion[2].z;
    u_xlat0.z = dot(u_xlat1.xyz, u_xlat2.xyz);
    SV_Target0 = u_xlat0;
    return;
}

#endif
