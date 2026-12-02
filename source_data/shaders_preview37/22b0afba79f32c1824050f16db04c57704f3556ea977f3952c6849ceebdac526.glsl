#ifdef VERTEX
#version 100

uniform 	vec4 hlslcc_mtx4x4unity_ObjectToWorld[4];
uniform 	vec4 hlslcc_mtx4x4unity_MatrixVP[4];
attribute highp vec4 in_POSITION0;
varying highp vec4 vs_TEXCOORD0;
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
#version 100

#ifdef GL_FRAGMENT_PRECISION_HIGH
    precision highp float;
#else
    precision mediump float;
#endif
precision highp int;
uniform 	vec4 _GrabTexture_TexelSize;
uniform 	float _Size;
uniform lowp sampler2D _GrabTexture;
varying highp vec4 vs_TEXCOORD0;
#define SV_Target0 gl_FragData[0]
vec4 u_xlat0;
lowp vec4 u_xlat10_0;
vec4 u_xlat1;
lowp vec4 u_xlat10_1;
vec4 u_xlat2;
lowp vec4 u_xlat10_2;
vec4 u_xlat3;
lowp vec4 u_xlat10_3;
lowp vec4 u_xlat10_4;
vec2 u_xlat6;
void main()
{
    u_xlat0.xz = vs_TEXCOORD0.xx;
    u_xlat1.x = _GrabTexture_TexelSize.y * _Size;
    u_xlat2 = u_xlat1.xxxx * vec4(-4.0, 3.0, -3.0, -2.0) + vs_TEXCOORD0.yyyy;
    u_xlat0.yw = u_xlat2.xz;
    u_xlat0 = u_xlat0 / vs_TEXCOORD0.wwww;
    u_xlat10_3 = texture2D(_GrabTexture, u_xlat0.zw);
    u_xlat10_0 = texture2D(_GrabTexture, u_xlat0.xy);
    u_xlat3 = u_xlat10_3 * vec4(0.0900000036, 0.0900000036, 0.0900000036, 0.0900000036);
    u_xlat0 = u_xlat10_0 * vec4(0.0500000007, 0.0500000007, 0.0500000007, 0.0500000007) + u_xlat3;
    u_xlat3.y = u_xlat2.w;
    u_xlat3.xz = vs_TEXCOORD0.xx;
    u_xlat6.xy = u_xlat3.xy / vs_TEXCOORD0.ww;
    u_xlat10_4 = texture2D(_GrabTexture, u_xlat6.xy);
    u_xlat0 = u_xlat10_4 * vec4(0.119999997, 0.119999997, 0.119999997, 0.119999997) + u_xlat0;
    u_xlat3.w = (-_GrabTexture_TexelSize.y) * _Size + vs_TEXCOORD0.y;
    u_xlat6.xy = u_xlat3.zw / vs_TEXCOORD0.ww;
    u_xlat10_3 = texture2D(_GrabTexture, u_xlat6.xy);
    u_xlat0 = u_xlat10_3 * vec4(0.150000006, 0.150000006, 0.150000006, 0.150000006) + u_xlat0;
    u_xlat6.xy = vs_TEXCOORD0.xy / vs_TEXCOORD0.ww;
    u_xlat10_3 = texture2D(_GrabTexture, u_xlat6.xy);
    u_xlat0 = u_xlat10_3 * vec4(0.180000007, 0.180000007, 0.180000007, 0.180000007) + u_xlat0;
    u_xlat3.y = _GrabTexture_TexelSize.y * _Size + vs_TEXCOORD0.y;
    u_xlat3.xz = vs_TEXCOORD0.xx;
    u_xlat6.xy = u_xlat3.xy / vs_TEXCOORD0.ww;
    u_xlat10_4 = texture2D(_GrabTexture, u_xlat6.xy);
    u_xlat0 = u_xlat10_4 * vec4(0.150000006, 0.150000006, 0.150000006, 0.150000006) + u_xlat0;
    u_xlat3.w = u_xlat1.x * 2.0 + vs_TEXCOORD0.y;
    u_xlat2.w = u_xlat1.x * 4.0 + vs_TEXCOORD0.y;
    u_xlat1.xy = u_xlat3.zw / vs_TEXCOORD0.ww;
    u_xlat10_1 = texture2D(_GrabTexture, u_xlat1.xy);
    u_xlat0 = u_xlat10_1 * vec4(0.119999997, 0.119999997, 0.119999997, 0.119999997) + u_xlat0;
    u_xlat2.xz = vs_TEXCOORD0.xx;
    u_xlat1 = u_xlat2 / vs_TEXCOORD0.wwww;
    u_xlat10_2 = texture2D(_GrabTexture, u_xlat1.zw);
    u_xlat10_1 = texture2D(_GrabTexture, u_xlat1.xy);
    u_xlat0 = u_xlat10_1 * vec4(0.0900000036, 0.0900000036, 0.0900000036, 0.0900000036) + u_xlat0;
    u_xlat0 = u_xlat10_2 * vec4(0.0500000007, 0.0500000007, 0.0500000007, 0.0500000007) + u_xlat0;
    SV_Target0 = u_xlat0;
    return;
}

#endif
