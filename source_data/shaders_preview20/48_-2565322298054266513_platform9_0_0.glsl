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
uniform 	vec3 _WorldSpaceCameraPos;
uniform 	vec4 _ProjectionParams;
uniform 	vec4 hlslcc_mtx4x4unity_ObjectToWorld[4];
uniform 	vec4 hlslcc_mtx4x4unity_WorldToObject[4];
uniform 	vec4 hlslcc_mtx4x4unity_MatrixVP[4];
in highp vec4 in_POSITION0;
in highp vec3 in_NORMAL0;
out highp vec4 vs_TEXCOORD0;
out highp vec3 vs_NORMAL0;
out highp vec3 vs_TEXCOORD3;
vec4 u_xlat0;
vec4 u_xlat1;
vec4 u_xlat2;
float u_xlat9;
void main()
{
    u_xlat0 = in_POSITION0.yyyy * hlslcc_mtx4x4unity_ObjectToWorld[1];
    u_xlat0 = hlslcc_mtx4x4unity_ObjectToWorld[0] * in_POSITION0.xxxx + u_xlat0;
    u_xlat0 = hlslcc_mtx4x4unity_ObjectToWorld[2] * in_POSITION0.zzzz + u_xlat0;
    u_xlat1 = u_xlat0 + hlslcc_mtx4x4unity_ObjectToWorld[3];
    u_xlat0.xyz = hlslcc_mtx4x4unity_ObjectToWorld[3].xyz * in_POSITION0.www + u_xlat0.xyz;
    u_xlat0.xyz = (-u_xlat0.xyz) + _WorldSpaceCameraPos.xyz;
    u_xlat2 = u_xlat1.yyyy * hlslcc_mtx4x4unity_MatrixVP[1];
    u_xlat2 = hlslcc_mtx4x4unity_MatrixVP[0] * u_xlat1.xxxx + u_xlat2;
    u_xlat2 = hlslcc_mtx4x4unity_MatrixVP[2] * u_xlat1.zzzz + u_xlat2;
    u_xlat1 = hlslcc_mtx4x4unity_MatrixVP[3] * u_xlat1.wwww + u_xlat2;
    gl_Position = u_xlat1;
    u_xlat9 = u_xlat1.y * _ProjectionParams.x;
    u_xlat2.w = u_xlat9 * 0.5;
    u_xlat2.xz = u_xlat1.xw * vec2(0.5, 0.5);
    vs_TEXCOORD0.zw = u_xlat1.zw;
    vs_TEXCOORD0.xy = u_xlat2.zz + u_xlat2.xw;
    u_xlat1.x = dot(in_NORMAL0.xyz, hlslcc_mtx4x4unity_WorldToObject[0].xyz);
    u_xlat1.y = dot(in_NORMAL0.xyz, hlslcc_mtx4x4unity_WorldToObject[1].xyz);
    u_xlat1.z = dot(in_NORMAL0.xyz, hlslcc_mtx4x4unity_WorldToObject[2].xyz);
    u_xlat9 = dot(u_xlat1.xyz, u_xlat1.xyz);
    u_xlat9 = inversesqrt(u_xlat9);
    vs_NORMAL0.xyz = vec3(u_xlat9) * u_xlat1.xyz;
    u_xlat9 = dot(u_xlat0.xyz, u_xlat0.xyz);
    u_xlat9 = inversesqrt(u_xlat9);
    vs_TEXCOORD3.xyz = vec3(u_xlat9) * u_xlat0.xyz;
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
uniform 	vec4 _ModelsColor;
uniform 	vec4 _Color;
uniform 	vec4 _GradientColorTop;
uniform 	vec4 _GradientColorMiddle;
uniform 	vec4 _GradientColorBottom;
uniform 	float _GradientShiftTop;
uniform 	float _GradientShiftMiddle;
uniform 	float _GradientShiftBottom;
uniform 	float _TripleGradient;
uniform 	vec4 _OutlineShift;
in highp vec4 vs_TEXCOORD0;
in highp vec3 vs_NORMAL0;
in highp vec3 vs_TEXCOORD3;
layout(location = 0) out mediump vec4 SV_Target0;
vec3 u_xlat0;
bvec4 u_xlatb0;
vec4 u_xlat1;
bool u_xlatb1;
vec4 u_xlat2;
vec3 u_xlat3;
vec3 u_xlat4;
mediump vec3 u_xlat16_5;
bool u_xlatb6;
vec3 u_xlat7;
bool u_xlatb7;
bool u_xlatb13;
float u_xlat18;
void main()
{
    u_xlatb0 = lessThan(vec4(0.00999999978, 0.00999999978, 0.00999999978, 0.00999999978), _Color.wxyz);
    u_xlatb6 = u_xlatb0.z || u_xlatb0.y;
    u_xlatb6 = u_xlatb0.w || u_xlatb6;
    u_xlatb0.x = u_xlatb6 && u_xlatb0.x;
    u_xlat0.xyz = (u_xlatb0.x) ? _Color.xyz : _ModelsColor.xyz;
    u_xlat18 = abs(vs_NORMAL0.y) + abs(vs_NORMAL0.x);
    u_xlat18 = u_xlat18 * 4.0;
    u_xlat18 = min(u_xlat18, 1.0);
#ifdef UNITY_ADRENO_ES3
    u_xlatb1 = !!(0.0500000007<u_xlat18);
#else
    u_xlatb1 = 0.0500000007<u_xlat18;
#endif
    if(u_xlatb1){
        u_xlat1.x = max(vs_TEXCOORD0.w, 9.99999975e-05);
        u_xlat1.x = vs_TEXCOORD0.y / u_xlat1.x;
#ifdef UNITY_ADRENO_ES3
        u_xlatb7 = !!(0.5<_TripleGradient);
#else
        u_xlatb7 = 0.5<_TripleGradient;
#endif
#ifdef UNITY_ADRENO_ES3
        u_xlatb13 = !!(u_xlat1.x<_GradientShiftMiddle);
#else
        u_xlatb13 = u_xlat1.x<_GradientShiftMiddle;
#endif
        u_xlat2.xyz = u_xlat1.xxx + (-vec3(_GradientShiftBottom, _GradientShiftMiddle, _GradientShiftBottom));
        u_xlat3.xyz = (-vec3(_GradientShiftBottom, _GradientShiftMiddle, _GradientShiftBottom)) + vec3(_GradientShiftMiddle, _GradientShiftTop, _GradientShiftTop);
        u_xlat3.xyz = max(u_xlat3.xyz, vec3(0.00100000005, 0.00100000005, 0.00100000005));
        u_xlat2.xyw = u_xlat2.xyz / u_xlat3.xyz;
#ifdef UNITY_ADRENO_ES3
        u_xlat2.xyw = min(max(u_xlat2.xyw, 0.0), 1.0);
#else
        u_xlat2.xyw = clamp(u_xlat2.xyw, 0.0, 1.0);
#endif
        u_xlat3.xyz = _GradientColorMiddle.xyz + (-_GradientColorBottom.xyz);
        u_xlat3.xyz = u_xlat2.xxx * u_xlat3.xyz + _GradientColorBottom.xyz;
        u_xlat4.xyz = _GradientColorTop.xyz + (-_GradientColorMiddle.xyz);
        u_xlat4.xyz = u_xlat2.yyy * u_xlat4.xyz + _GradientColorMiddle.xyz;
        u_xlat16_5.xyz = (bool(u_xlatb13)) ? u_xlat3.xyz : u_xlat4.xyz;
        u_xlat1.xzw = _GradientColorTop.xyz + (-_GradientColorBottom.xyz);
        u_xlat1.xzw = u_xlat2.www * u_xlat1.xzw + _GradientColorBottom.xyz;
        u_xlat16_5.xyz = (bool(u_xlatb7)) ? u_xlat16_5.xyz : u_xlat1.xzw;
        u_xlat1.x = dot(vs_NORMAL0.xyz, vs_TEXCOORD3.xyz);
#ifdef UNITY_ADRENO_ES3
        u_xlat1.x = min(max(u_xlat1.x, 0.0), 1.0);
#else
        u_xlat1.x = clamp(u_xlat1.x, 0.0, 1.0);
#endif
        u_xlat3.xy = _OutlineShift.xy;
        u_xlat3.z = 1.0;
        u_xlat7.x = dot(u_xlat3.xyz, u_xlat3.xyz);
        u_xlat7.x = inversesqrt(u_xlat7.x);
        u_xlat7.xyz = u_xlat7.xxx * u_xlat3.xyz;
        u_xlat7.x = dot(vs_NORMAL0.xyz, u_xlat7.xyz);
#ifdef UNITY_ADRENO_ES3
        u_xlat7.x = min(max(u_xlat7.x, 0.0), 1.0);
#else
        u_xlat7.x = clamp(u_xlat7.x, 0.0, 1.0);
#endif
        u_xlat1.x = (-u_xlat1.x) + 1.0;
        u_xlat1.x = log2(u_xlat1.x);
        u_xlat1.x = u_xlat1.x * 2.5;
        u_xlat1.x = exp2(u_xlat1.x);
        u_xlat7.x = u_xlat7.x * 0.699999988 + 0.300000012;
        u_xlat1.x = u_xlat7.x * u_xlat1.x;
        u_xlat7.x = (-_GradientShiftBottom) + 1.0;
        u_xlat7.x = max(u_xlat7.x, 0.00100000005);
        u_xlat7.x = u_xlat2.z / u_xlat7.x;
#ifdef UNITY_ADRENO_ES3
        u_xlat7.x = min(max(u_xlat7.x, 0.0), 1.0);
#else
        u_xlat7.x = clamp(u_xlat7.x, 0.0, 1.0);
#endif
        u_xlat7.x = u_xlat7.x * 0.699999988 + 0.300000012;
        u_xlat1.x = u_xlat7.x * u_xlat1.x;
        u_xlat18 = u_xlat18 * u_xlat1.x;
        u_xlat18 = u_xlat18 * 1.79999995;
        u_xlat18 = min(u_xlat18, 1.0);
        u_xlat1.xyz = (-u_xlat0.xyz) + u_xlat16_5.xyz;
        u_xlat0.xyz = vec3(u_xlat18) * u_xlat1.xyz + u_xlat0.xyz;
    }
    SV_Target0.xyz = u_xlat0.xyz;
    SV_Target0.w = 1.0;
    return;
}

#endif
