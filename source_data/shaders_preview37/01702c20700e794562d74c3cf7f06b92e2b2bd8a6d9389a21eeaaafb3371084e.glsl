#ifdef VERTEX
#version 100

uniform 	vec4 hlslcc_mtx4x4unity_ObjectToWorld[4];
uniform 	vec4 hlslcc_mtx4x4unity_MatrixVP[4];
uniform 	vec4 _MainTex0_ST;
uniform 	vec4 _MainTex1_ST;
uniform 	vec4 _MainTex2_ST;
uniform 	vec4 _MainTex3_ST;
uniform 	vec4 _MainTex4_ST;
uniform 	vec4 _MainTex5_ST;
uniform 	vec4 _MainTex6_ST;
uniform 	vec4 _MainTex7_ST;
attribute highp vec4 in_POSITION0;
attribute highp vec3 in_TEXCOORD0;
attribute highp vec4 in_COLOR0;
varying highp vec3 vs_TEXCOORD0;
varying highp vec4 vs_COLOR0;
vec4 u_xlat0;
int u_xlatu0;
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
    u_xlatu0 = int(in_TEXCOORD0.z);
    if(int(u_xlatu0) == 0) {
        u_xlat0.xy = in_TEXCOORD0.xy * _MainTex0_ST.xy + _MainTex0_ST.zw;
    } else if(int(u_xlatu0) == 1) {
        u_xlat0.xy = in_TEXCOORD0.xy * _MainTex1_ST.xy + _MainTex1_ST.zw;
    } else if(int(u_xlatu0) == 2) {
        u_xlat0.xy = in_TEXCOORD0.xy * _MainTex2_ST.xy + _MainTex2_ST.zw;
    } else if(int(u_xlatu0) == 3) {
        u_xlat0.xy = in_TEXCOORD0.xy * _MainTex3_ST.xy + _MainTex3_ST.zw;
    } else if(int(u_xlatu0) == 4) {
        u_xlat0.xy = in_TEXCOORD0.xy * _MainTex4_ST.xy + _MainTex4_ST.zw;
    } else if(int(u_xlatu0) == 5) {
        u_xlat0.xy = in_TEXCOORD0.xy * _MainTex5_ST.xy + _MainTex5_ST.zw;
    } else if(int(u_xlatu0) == 6) {
        u_xlat0.xy = in_TEXCOORD0.xy * _MainTex6_ST.xy + _MainTex6_ST.zw;
    } else if(int(u_xlatu0) == 7) {
        u_xlat0.xy = in_TEXCOORD0.xy * _MainTex7_ST.xy + _MainTex7_ST.zw;
    } else {
        u_xlat0.x = float(0.0);
        u_xlat0.y = float(0.0);
    }
    vs_TEXCOORD0.xy = u_xlat0.xy;
    vs_COLOR0 = in_COLOR0;
    vs_TEXCOORD0.z = in_TEXCOORD0.z;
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
uniform lowp sampler2D _MainTex0;
uniform lowp sampler2D _MainTex1;
uniform lowp sampler2D _MainTex2;
uniform lowp sampler2D _MainTex3;
uniform lowp sampler2D _MainTex4;
uniform lowp sampler2D _MainTex5;
uniform lowp sampler2D _MainTex6;
uniform lowp sampler2D _MainTex7;
varying highp vec3 vs_TEXCOORD0;
varying highp vec4 vs_COLOR0;
#define SV_Target0 gl_FragData[0]
vec4 u_xlat0;
mediump vec4 u_xlat16_0;
lowp vec4 u_xlat10_0;
int u_xlatu0;
lowp vec4 u_xlat10_1;
void main()
{
    u_xlatu0 = int(vs_TEXCOORD0.z);
    if(int(u_xlatu0) == 0) {
        u_xlat10_1 = texture2D(_MainTex0, vs_TEXCOORD0.xy);
        u_xlat16_0 = u_xlat10_1;
    } else if(int(u_xlatu0) == 1) {
        u_xlat10_1 = texture2D(_MainTex1, vs_TEXCOORD0.xy);
        u_xlat16_0 = u_xlat10_1;
    } else if(int(u_xlatu0) == 2) {
        u_xlat10_1 = texture2D(_MainTex2, vs_TEXCOORD0.xy);
        u_xlat16_0 = u_xlat10_1;
    } else if(int(u_xlatu0) == 3) {
        u_xlat10_1 = texture2D(_MainTex3, vs_TEXCOORD0.xy);
        u_xlat16_0 = u_xlat10_1;
    } else if(int(u_xlatu0) == 4) {
        u_xlat10_0 = texture2D(_MainTex4, vs_TEXCOORD0.xy);
        u_xlat16_0 = u_xlat10_0;
    } else if(int(u_xlatu0) == 5) {
        u_xlat10_0 = texture2D(_MainTex5, vs_TEXCOORD0.xy);
        u_xlat16_0 = u_xlat10_0;
    } else if(int(u_xlatu0) == 6) {
        u_xlat10_0 = texture2D(_MainTex6, vs_TEXCOORD0.xy);
        u_xlat16_0 = u_xlat10_0;
    } else if(int(u_xlatu0) == 7) {
        u_xlat10_0 = texture2D(_MainTex7, vs_TEXCOORD0.xy);
        u_xlat16_0 = u_xlat10_0;
    } else {
        u_xlat16_0.x = float(1.0);
        u_xlat16_0.y = float(1.0);
        u_xlat16_0.z = float(1.0);
        u_xlat16_0.w = float(1.0);
    }
    u_xlat0 = u_xlat16_0 * vs_COLOR0;
    SV_Target0 = u_xlat0;
    return;
}

#endif
