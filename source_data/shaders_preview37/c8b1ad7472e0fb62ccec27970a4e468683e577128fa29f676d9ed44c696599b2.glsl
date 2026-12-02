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
uniform 	vec4 _MainTex_ST;
uniform lowp sampler2D _MainTex;
uniform lowp sampler2D _SecondTex;
varying highp vec2 vs_TEXCOORD0;
#define SV_Target0 gl_FragData[0]
vec2 u_xlat0;
lowp float u_xlat10_0;
vec3 u_xlat1;
mediump vec3 u_xlat16_2;
lowp vec2 u_xlat10_3;
mediump float u_xlat16_5;
void main()
{
    u_xlat0.y = vs_TEXCOORD0.y;
    u_xlat1.xyz = vs_TEXCOORD0.xxy * vec3(0.5, 0.5, 1.0);
    u_xlat0.x = _MainTex_ST.x * 0.5 + u_xlat1.x;
    u_xlat10_0 = texture2D(_MainTex, u_xlat0.xy).w;
    u_xlat16_2.x = u_xlat10_0 + -0.0627449974;
    SV_Target0.w = u_xlat16_2.x * 1.15625;
    u_xlat10_0 = texture2D(_MainTex, u_xlat1.yz).w;
    u_xlat10_3.xy = texture2D(_SecondTex, u_xlat1.yz).xy;
    u_xlat16_2.xyz = u_xlat10_3.yxx * vec3(1.59375, 0.390625, 1.984375);
    u_xlat16_5 = u_xlat10_0 * 1.15625 + (-u_xlat16_2.y);
    u_xlat16_2.xz = vec2(u_xlat10_0) * vec2(1.15625, 1.15625) + u_xlat16_2.xz;
    SV_Target0.xz = u_xlat16_2.xz + vec2(-0.872539997, -1.06861997);
    u_xlat16_2.x = (-u_xlat10_3.y) * 0.8125 + u_xlat16_5;
    SV_Target0.y = u_xlat16_2.x + 0.531369984;
    return;
}

#endif
