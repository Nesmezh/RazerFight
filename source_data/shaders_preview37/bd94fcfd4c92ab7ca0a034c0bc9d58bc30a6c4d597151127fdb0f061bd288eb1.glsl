#ifdef VERTEX
#version 100

uniform 	vec4 hlslcc_mtx4x4unity_ObjectToWorld[4];
uniform 	vec4 hlslcc_mtx4x4unity_MatrixVP[4];
attribute highp vec4 in_POSITION0;
attribute highp vec3 in_TEXCOORD0;
varying highp vec3 vs_TEXCOORD0;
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
    vs_TEXCOORD0.xyz = in_TEXCOORD0.xyz;
    return;
}

#endif
#ifdef FRAGMENT
#version 100
#extension GL_OES_texture_storage_multisample_2d_array : require

#ifdef GL_FRAGMENT_PRECISION_HIGH
    precision highp float;
#else
    precision mediump float;
#endif
precision highp int;
uniform 	int _UndoOutputSRGB;
uniform 	int _ShouldYFlip;
uniform 	mediump vec4 _Levels;
uniform 	mediump vec4 _Channels;
uniform 	float _MainTexWidth;
uniform 	float _MainTexHeight;
uniform 	float _MainTexDepth;
uniform highp sampler2DMSArray _MainTex;
varying highp vec3 vs_TEXCOORD0;
#define SV_Target0 gl_FragData[0]
vec4 u_xlat0;
ivec4 u_xlatu0;
vec4 u_xlat1;
bool u_xlatb1;
vec3 u_xlat2;
int u_xlati2;
vec4 u_xlat3;
mediump float u_xlat16_4;
float u_xlat6;
bool u_xlatb7;
void main()
{
    u_xlat0.x = (-vs_TEXCOORD0.y) + 1.0;
    u_xlat0.y = (_ShouldYFlip != 0) ? u_xlat0.x : vs_TEXCOORD0.y;
    u_xlat0.xz = vs_TEXCOORD0.xz;
    u_xlat0.xyz = u_xlat0.xyz * vec3(_MainTexWidth, _MainTexHeight, _MainTexDepth);
    u_xlatu0.xyz =  ivec3(ivec3(u_xlat0.xyz));
    u_xlatu0.w = 0;
    u_xlat1.x = float(0.0);
    u_xlat1.y = float(0.0);
    u_xlat1.z = float(0.0);
    u_xlat1.w = float(0.0);
    for(int u_xlati_loop_1 = 0 ; u_xlati_loop_1<8 ; u_xlati_loop_1++)
    {
        u_xlat3 = texelFetch(_MainTex, ivec3(u_xlatu0.xyz), u_xlati_loop_1);
        u_xlat1 = u_xlat1 + u_xlat3;
    }
    u_xlat0 = u_xlat1 * vec4(0.125, 0.125, 0.125, 0.125) + (-_Levels.xxxx);
    u_xlat16_4 = (-_Levels.x) + _Levels.y;
    u_xlat0 = u_xlat0 / vec4(u_xlat16_4);
    u_xlat0 = u_xlat0 * _Channels;
    u_xlat1.x = dot(_Channels, vec4(1.0, 1.0, 1.0, 1.0));
    u_xlatb1 = u_xlat1.x==1.0;
    u_xlat6 = dot(u_xlat0, vec4(1.0, 1.0, 1.0, 1.0));
    u_xlat0 = (bool(u_xlatb1)) ? vec4(u_xlat6) : u_xlat0;
    u_xlat1.xyz = u_xlat0.xyz;
    u_xlat1.xyz = clamp(u_xlat1.xyz, 0.0, 1.0);
    u_xlat2.xyz = u_xlat1.xyz * vec3(0.305306017, 0.305306017, 0.305306017) + vec3(0.682171106, 0.682171106, 0.682171106);
    u_xlat2.xyz = u_xlat1.xyz * u_xlat2.xyz + vec3(0.0125228781, 0.0125228781, 0.0125228781);
    u_xlat1.xyz = u_xlat1.xyz * u_xlat2.xyz;
    SV_Target0.xyz = (_UndoOutputSRGB != 0) ? u_xlat1.xyz : u_xlat0.xyz;
    SV_Target0.w = u_xlat0.w;
    return;
}

#endif
