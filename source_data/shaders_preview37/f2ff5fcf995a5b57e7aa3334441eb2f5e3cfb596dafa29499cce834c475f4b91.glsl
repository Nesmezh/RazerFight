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
uniform 	vec4 _MainTex_ST;
in highp vec4 in_POSITION0;
in highp vec2 in_TEXCOORD0;
out highp vec2 vs_TEXCOORD0;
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
uniform 	float _NitsForPaperWhite;
uniform 	int _ColorGamut;
uniform 	float _MaxDisplayNits;
UNITY_LOCATION(0) uniform highp sampler2D _MainTex;
in highp vec2 vs_TEXCOORD0;
layout(location = 0) out highp vec4 SV_Target0;
vec4 u_xlat0;
vec3 u_xlat1;
bvec3 u_xlatb1;
vec3 u_xlat2;
vec3 u_xlat3;
bvec3 u_xlatb3;
vec3 u_xlat4;
vec3 u_xlat5;
vec3 u_xlat7;
void main()
{
    u_xlat0 = texture(_MainTex, vs_TEXCOORD0.xy);
    u_xlatb1.xyz = greaterThanEqual(vec4(0.0404499993, 0.0404499993, 0.0404499993, 0.0), u_xlat0.xyzx).xyz;
    u_xlat2.xyz = u_xlat0.xyz * vec3(0.0773993805, 0.0773993805, 0.0773993805);
    u_xlatb3.xyz = lessThan(u_xlat0.xyzx, vec4(1.0, 1.0, 1.0, 0.0)).xyz;
    u_xlat4.xyz = u_xlat0.xyz + vec3(0.0549999997, 0.0549999997, 0.0549999997);
    u_xlat4.xyz = u_xlat4.xyz * vec3(0.947867334, 0.947867334, 0.947867334);
    u_xlat4.xyz = log2(u_xlat4.xyz);
    u_xlat4.xyz = u_xlat4.xyz * vec3(2.4000001, 2.4000001, 2.4000001);
    u_xlat4.xyz = exp2(u_xlat4.xyz);
    u_xlat5.xyz = log2(u_xlat0.xyz);
    u_xlat5.xyz = u_xlat5.xyz * vec3(2.20000005, 2.20000005, 2.20000005);
    u_xlat5.xyz = exp2(u_xlat5.xyz);
    u_xlat3.x = (u_xlatb3.x) ? u_xlat4.x : u_xlat5.x;
    u_xlat3.y = (u_xlatb3.y) ? u_xlat4.y : u_xlat5.y;
    u_xlat3.z = (u_xlatb3.z) ? u_xlat4.z : u_xlat5.z;
    u_xlat0.x = (u_xlatb1.x) ? u_xlat2.x : u_xlat3.x;
    u_xlat0.y = (u_xlatb1.y) ? u_xlat2.y : u_xlat3.y;
    u_xlat0.z = (u_xlatb1.z) ? u_xlat2.z : u_xlat3.z;
    if(_ColorGamut != 0) {
        u_xlatb1.x = _ColorGamut==4;
        if(u_xlatb1.x){
            u_xlat1.x = _NitsForPaperWhite * 9.99999975e-05;
            u_xlat2.x = dot(vec3(0.627402008, 0.329291999, 0.0433060005), u_xlat0.xyz);
            u_xlat2.y = dot(vec3(0.0690950006, 0.919543982, 0.0113599999), u_xlat0.xyz);
            u_xlat2.z = dot(vec3(0.0163940005, 0.0880279988, 0.895578027), u_xlat0.xyz);
            u_xlat1.xyz = u_xlat1.xxx * u_xlat2.xyz;
            u_xlat1.xyz = log2(abs(u_xlat1.xyz));
            u_xlat1.xyz = u_xlat1.xyz * vec3(0.159301758, 0.159301758, 0.159301758);
            u_xlat1.xyz = exp2(u_xlat1.xyz);
            u_xlat2.xyz = u_xlat1.xyz * vec3(18.8515625, 18.8515625, 18.8515625) + vec3(0.8359375, 0.8359375, 0.8359375);
            u_xlat1.xyz = u_xlat1.xyz * vec3(18.6875, 18.6875, 18.6875) + vec3(1.0, 1.0, 1.0);
            u_xlat1.xyz = u_xlat2.xyz / u_xlat1.xyz;
            u_xlat1.xyz = log2(u_xlat1.xyz);
            u_xlat1.xyz = u_xlat1.xyz * vec3(78.84375, 78.84375, 78.84375);
            u_xlat0.xyz = exp2(u_xlat1.xyz);
        } else {
            u_xlatb1.x = _ColorGamut==6;
            u_xlat7.x = _NitsForPaperWhite / _MaxDisplayNits;
            u_xlat2.x = dot(vec2(0.822462022, 0.177537993), u_xlat0.xy);
            u_xlat2.y = dot(vec2(0.0331940018, 0.966805995), u_xlat0.xy);
            u_xlat2.z = dot(vec3(0.0170830004, 0.0723970011, 0.910520017), u_xlat0.xyz);
            u_xlat7.xyz = u_xlat7.xxx * u_xlat2.xyz;
            u_xlat7.xyz = log2(abs(u_xlat7.xyz));
            u_xlat7.xyz = u_xlat7.xyz * vec3(0.454545468, 0.454545468, 0.454545468);
            u_xlat7.xyz = exp2(u_xlat7.xyz);
            u_xlat2.x = _NitsForPaperWhite * 0.0125000002;
            u_xlat2.xyz = u_xlat0.xyz * u_xlat2.xxx;
            u_xlat0.xyz = (u_xlatb1.x) ? u_xlat7.xyz : u_xlat2.xyz;
        }
    }
    SV_Target0 = u_xlat0;
    return;
}

#endif
