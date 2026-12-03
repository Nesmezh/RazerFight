#ifdef VERTEX
#version 100

uniform 	vec4 hlslcc_mtx4x4unity_ObjectToWorld[4];
uniform 	vec4 hlslcc_mtx4x4unity_MatrixVP[4];
uniform 	vec4 _MainTex_ST;
uniform 	vec4 _ChromaTex_ST;
attribute highp vec4 in_POSITION0;
attribute highp vec4 in_TEXCOORD0;
varying highp vec2 vs_TEXCOORD0;
varying highp vec2 vs_TEXCOORD1;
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
    vs_TEXCOORD0.xy = in_TEXCOORD0.xy * _MainTex_ST.xy + _MainTex_ST.zw;
    vs_TEXCOORD1.xy = in_TEXCOORD0.xy * _ChromaTex_ST.xy + _ChromaTex_ST.zw;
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
uniform lowp sampler2D _MainTex;
uniform lowp sampler2D _ChromaTex;
varying highp vec2 vs_TEXCOORD0;
varying highp vec2 vs_TEXCOORD1;
#define SV_Target0 gl_FragData[0]
vec3 u_xlat0;
lowp float u_xlat10_0;
vec3 u_xlat1;
lowp vec2 u_xlat10_1;
bvec2 u_xlatb1;
float u_xlat4;
float u_xlat6;
bool u_xlatb6;
void main()
{
    u_xlat10_0 = texture2D(_MainTex, vs_TEXCOORD0.xy).x;
    u_xlat0.x = u_xlat10_0 + -0.0625;
    u_xlat10_1.xy = texture2D(_ChromaTex, vs_TEXCOORD1.xy).xy;
    u_xlat0.yz = u_xlat10_1.xy + vec2(-0.5, -0.5);
    u_xlat6 = dot(vec2(1.16439998, 1.79270005), u_xlat0.xz);
    u_xlat1.x = log2(u_xlat6);
    u_xlat4 = dot(vec3(1.16439998, -0.213300005, -0.532899976), u_xlat0.xyz);
    u_xlat0.x = dot(vec2(1.16439998, 2.11240005), u_xlat0.xy);
    u_xlat1.z = log2(u_xlat0.x);
    u_xlat1.y = log2(u_xlat4);
    u_xlat0.xyz = u_xlat1.xyz * vec3(2.20000005, 2.20000005, 2.20000005);
    u_xlat0.xyz = exp2(u_xlat0.xyz);
    u_xlatb1.xy = lessThan(vs_TEXCOORD0.xyxx, vec4(0.0, 0.0, 0.0, 0.0)).xy;
    u_xlatb6 = u_xlatb1.y || u_xlatb1.x;
    u_xlatb1.xy = lessThan(vec4(1.0, 1.0, 0.0, 0.0), vs_TEXCOORD0.xyxx).xy;
    u_xlatb6 = u_xlatb6 || u_xlatb1.x;
    u_xlatb6 = u_xlatb1.y || u_xlatb6;
    SV_Target0.xyz = (bool(u_xlatb6)) ? vec3(0.0, 0.0, 0.0) : u_xlat0.xyz;
    SV_Target0.w = 1.0;
    return;
}

#endif
