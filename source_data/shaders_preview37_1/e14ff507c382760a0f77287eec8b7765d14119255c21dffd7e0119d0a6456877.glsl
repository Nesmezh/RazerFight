#ifdef VERTEX
#version 100

uniform 	vec4 hlslcc_mtx4x4unity_ObjectToWorld[4];
uniform 	vec4 hlslcc_mtx4x4unity_MatrixV[4];
uniform 	vec4 hlslcc_mtx4x4unity_MatrixVP[4];
uniform 	vec4 _MainTex_ST;
uniform 	vec4 hlslcc_mtx4x4unity_GUIClipTextureMatrix[4];
attribute highp vec4 in_POSITION0;
attribute mediump vec4 in_COLOR0;
attribute highp vec2 in_TEXCOORD0;
varying mediump vec4 vs_COLOR0;
varying highp vec2 vs_TEXCOORD0;
varying highp vec2 vs_TEXCOORD1;
varying highp vec4 vs_TEXCOORD2;
vec4 u_xlat0;
vec4 u_xlat1;
vec2 u_xlat2;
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
    u_xlat1.xy = u_xlat0.yy * hlslcc_mtx4x4unity_MatrixV[1].xy;
    u_xlat0.xy = hlslcc_mtx4x4unity_MatrixV[0].xy * u_xlat0.xx + u_xlat1.xy;
    u_xlat0.xy = hlslcc_mtx4x4unity_MatrixV[2].xy * u_xlat0.zz + u_xlat0.xy;
    u_xlat0.xy = hlslcc_mtx4x4unity_MatrixV[3].xy * u_xlat0.ww + u_xlat0.xy;
    u_xlat2.xy = u_xlat0.yy * hlslcc_mtx4x4unity_GUIClipTextureMatrix[1].xy;
    u_xlat0.xy = hlslcc_mtx4x4unity_GUIClipTextureMatrix[0].xy * u_xlat0.xx + u_xlat2.xy;
    vs_TEXCOORD1.xy = u_xlat0.xy + hlslcc_mtx4x4unity_GUIClipTextureMatrix[3].xy;
    vs_TEXCOORD0.xy = in_TEXCOORD0.xy * _MainTex_ST.xy + _MainTex_ST.zw;
    vs_TEXCOORD2 = in_POSITION0;
    return;
}

#endif
#ifdef FRAGMENT
#version 100
#ifdef GL_OES_standard_derivatives
#extension GL_OES_standard_derivatives : enable
#endif

#ifdef GL_FRAGMENT_PRECISION_HIGH
    precision highp float;
#else
    precision mediump float;
#endif
precision highp int;
uniform 	int _ManualTex2SRGB;
uniform 	int _SrcBlend;
uniform 	float _CornerRadiuses[4];
uniform 	float _BorderWidths[4];
uniform 	float _Rect[4];
uniform 	vec4 _BorderColors[4];
uniform lowp sampler2D _MainTex;
uniform lowp sampler2D _GUIClipTexture;
varying mediump vec4 vs_COLOR0;
varying highp vec2 vs_TEXCOORD0;
varying highp vec2 vs_TEXCOORD1;
varying highp vec4 vs_TEXCOORD2;
#define SV_Target0 gl_FragData[0]
vec4 u_xlat0;
float u_xlat1;
lowp vec4 u_xlat10_1;
ivec3 u_xlati1;
bool u_xlatb1;
mediump vec3 u_xlat16_2;
vec4 u_xlat3;
bvec3 u_xlatb3;
vec4 u_xlat4;
int u_xlati4;
bvec2 u_xlatb4;
vec4 u_xlat5;
vec4 u_xlat6;
vec4 u_xlat7;
bvec2 u_xlatb7;
vec3 u_xlat8;
mediump vec3 u_xlat16_8;
vec3 u_xlat9;
lowp vec3 u_xlat10_9;
bvec2 u_xlatb9;
float u_xlat10;
bool u_xlatb10;
int u_xlati12;
bool u_xlatb12;
bool u_xlatb13;
float u_xlat18;
int u_xlati18;
bool u_xlatb18;
float u_xlat19;
bool u_xlatb19;
float u_xlat21;
bool u_xlatb21;
int u_xlati22;
float u_xlat27;
int u_xlati27;
bool u_xlatb27;
float u_xlat28;
float u_xlat29;
mediump float u_xlat16_29;
bool u_xlatb30;
#define UNITY_DYNAMIC_INDEX_ES2 0




float _CornerRadiusesDynamicIndex(int i){
#if UNITY_DYNAMIC_INDEX_ES2
    return _CornerRadiuses[i];
#else
#define d_ar _CornerRadiuses
    if (i <= 0) return d_ar[0]; else if (i == 1) return d_ar[1]; else if (i == 2) return d_ar[2]; else if (i == 3) return d_ar[3];
    return d_ar[0];
#undef d_ar
#endif
}


vec4 _BorderColorsDynamicIndex(int i){
#if UNITY_DYNAMIC_INDEX_ES2
    return _BorderColors[i];
#else
#define d_ar _BorderColors
    if (i <= 0) return d_ar[0]; else if (i == 1) return d_ar[1]; else if (i == 2) return d_ar[2]; else if (i == 3) return d_ar[3];
    return d_ar[0];
#undef d_ar
#endif
}

void main()
{
    u_xlat0.x = dFdx(vs_TEXCOORD2.x);
    u_xlat0.x = float(1.0) / abs(u_xlat0.x);
    u_xlat10_1 = texture2D(_MainTex, vs_TEXCOORD0.xy);
    u_xlat16_2.xyz = max(u_xlat10_1.xyz, vec3(0.0, 0.0, 0.0));
    u_xlat9.xyz = log2(u_xlat16_2.xyz);
    u_xlat9.xyz = u_xlat9.xyz * vec3(0.416666657, 0.416666657, 0.416666657);
    u_xlat9.xyz = exp2(u_xlat9.xyz);
    u_xlat9.xyz = u_xlat9.xyz * vec3(1.05499995, 1.05499995, 1.05499995) + vec3(-0.0549999997, -0.0549999997, -0.0549999997);
    u_xlat9.xyz = max(u_xlat9.xyz, vec3(0.0, 0.0, 0.0));
    u_xlat16_2.xyz = (_ManualTex2SRGB != 0) ? u_xlat9.xyz : u_xlat10_1.xyz;
    u_xlat9.x = vs_TEXCOORD2.x + (-_Rect[0]);
    u_xlat9.x = (-_Rect[2]) * 0.5 + u_xlat9.x;
    u_xlat18 = vs_TEXCOORD2.y + (-_Rect[1]);
    u_xlat9.y = (-_Rect[3]) * 0.5 + u_xlat18;
    u_xlatb9.xy = greaterThanEqual(vec4(0.0, 0.0, 0.0, 0.0), u_xlat9.xyxx).xy;
    u_xlati1.xyz = (u_xlatb9.y) ? ivec3(0, 1, 2) : ivec3(3, 2, 8);
    u_xlati27 = (u_xlatb9.x) ? u_xlati1.x : u_xlati1.y;
    u_xlati1.x = (u_xlatb9.x) ? 1 : 4;
    u_xlat3.y = _Rect[0] + _CornerRadiusesDynamicIndex(u_xlati27);
    u_xlat4.y = _Rect[1] + _CornerRadiusesDynamicIndex(u_xlati27);
    u_xlat3.w = _BorderWidths[0] + _Rect[0];
    u_xlat4.w = _BorderWidths[1] + _Rect[1];
    u_xlat5.x = _Rect[0] + _Rect[2];
    u_xlat5.y = u_xlat5.x + (-_CornerRadiusesDynamicIndex(u_xlati27));
    u_xlat5.w = u_xlat5.x + (-_BorderWidths[2]);
    u_xlat3.x = _Rect[0];
    u_xlat3.z = _BorderWidths[0];
    u_xlat5.z = _BorderWidths[2];
    u_xlat5 = (u_xlatb9.x) ? u_xlat3 : u_xlat5;
    u_xlat6.x = _Rect[1] + _Rect[3];
    u_xlat6.y = u_xlat6.x + (-_CornerRadiusesDynamicIndex(u_xlati27));
    u_xlat6.w = u_xlat6.x + (-_BorderWidths[3]);
    u_xlat4.x = _Rect[1];
    u_xlat4.z = _BorderWidths[1];
    u_xlat6.z = _BorderWidths[3];
    u_xlat6 = (u_xlatb9.y) ? u_xlat4.yxzw : u_xlat6.yxzw;
    u_xlatb3.xy = greaterThanEqual(u_xlat5.ywyy, vs_TEXCOORD2.xxxx).xy;
    u_xlatb4.xy = greaterThanEqual(vs_TEXCOORD2.xxxx, u_xlat5.ywyy).xy;
    u_xlatb3.xy = (u_xlatb9.x) ? u_xlatb3.xy : u_xlatb4.xy;
    u_xlatb4.xy = greaterThanEqual(u_xlat6.xwxx, vs_TEXCOORD2.yyyy).xy;
    u_xlatb7.xy = greaterThanEqual(vs_TEXCOORD2.yyyy, u_xlat6.xwxx).xy;
    u_xlatb9.xy = (u_xlatb9.y) ? u_xlatb4.xy : u_xlatb7.xy;
    u_xlatb9.x = u_xlatb9.x && u_xlatb3.x;
    u_xlat10 = _BorderWidths[0] + _BorderWidths[2];
    u_xlat10 = (-u_xlat10) + _Rect[2];
    u_xlat3.x = _BorderWidths[1] + _BorderWidths[3];
    u_xlat3.x = (-u_xlat3.x) + _Rect[3];
    u_xlatb21 = vs_TEXCOORD2.x>=u_xlat3.w;
    u_xlat10 = u_xlat10 + u_xlat3.w;
    u_xlatb10 = u_xlat10>=vs_TEXCOORD2.x;
    u_xlatb10 = u_xlatb10 && u_xlatb21;
    u_xlatb21 = vs_TEXCOORD2.y>=u_xlat4.w;
    u_xlatb10 = u_xlatb10 && u_xlatb21;
    u_xlat3.x = u_xlat3.x + u_xlat4.w;
    u_xlatb3.x = u_xlat3.x>=vs_TEXCOORD2.y;
    u_xlatb10 = u_xlatb10 && u_xlatb3.x;
    u_xlatb3.xz = equal(ivec4(u_xlati27), ivec4(0, 0, 2, 0)).xz;
    u_xlatb3.x = u_xlatb3.z || u_xlatb3.x;
    u_xlatb21 = 0.0<_CornerRadiusesDynamicIndex(u_xlati27);
    u_xlatb21 = u_xlatb9.x && u_xlatb21;
    u_xlatb30 = 0.0<u_xlat5.z;
    u_xlati4 = u_xlatb30 ? 1 : int(0);
    u_xlatb13 = 0.0<u_xlat6.z;
    u_xlati22 = u_xlatb13 ? 1 : int(0);
    u_xlati22 = u_xlati1.z * u_xlati22;
    u_xlati4 = u_xlati4 * u_xlati1.x + u_xlati22;
    u_xlatb12 = u_xlatb3.y && u_xlatb30;
    u_xlatb18 = u_xlatb9.y && u_xlatb13;
    u_xlati12 = u_xlatb12 ? 1 : int(0);
    u_xlati18 = u_xlatb18 ? 1 : int(0);
    u_xlati18 = u_xlati1.z * u_xlati18;
    u_xlati18 = u_xlati12 * u_xlati1.x + u_xlati18;
    u_xlati18 = (u_xlatb10) ? 0 : u_xlati18;
    u_xlati18 = (u_xlatb21) ? u_xlati4 : u_xlati18;
    u_xlati12 = u_xlati1.z + u_xlati1.x;
    u_xlat3.x = (u_xlatb3.x) ? 1.0 : -1.0;
    u_xlat7.xz = u_xlat5.wy;
    u_xlat7.yw = u_xlat6.wx;
    u_xlat6.x = u_xlat5.x;
    u_xlat4.xz = (-u_xlat7.yx) + u_xlat6.yx;
    u_xlat3.xz = u_xlat3.xx * u_xlat4.xz;
    u_xlat4.x = dot(u_xlat3.xz, u_xlat3.xz);
    u_xlat4.x = inversesqrt(u_xlat4.x);
    u_xlat3.xz = u_xlat3.xz * u_xlat4.xx;
    u_xlat3.xz = u_xlat3.xz * vec2(100.0, 100.0) + u_xlat6.yx;
    u_xlat4.xz = (-u_xlat3.zx) + u_xlat6.xy;
    u_xlat3.xz = (-u_xlat3.xz) + vs_TEXCOORD2.yx;
    u_xlat21 = u_xlat3.z * u_xlat4.z;
    u_xlat3.x = u_xlat4.x * u_xlat3.x + (-u_xlat21);
    u_xlatb3.x = u_xlat3.x>=0.0;
    u_xlati1.x = (u_xlatb3.x) ? u_xlati1.x : u_xlati1.z;
    u_xlatb19 = u_xlati18!=u_xlati12;
    u_xlati18 = (u_xlatb19) ? u_xlati18 : u_xlati1.x;
    if(u_xlati18 == 0) {
        u_xlat16_8.xyz = u_xlat16_2.xyz * vs_COLOR0.xyz;
        u_xlat16_29 = u_xlat10_1.w * vs_COLOR0.w;
    } else {
        u_xlatb3.xyz = equal(ivec4(u_xlati18), ivec4(2, 4, 8, 0)).xyz;
        u_xlati18 = u_xlatb3.z ? 3 : int(0);
        u_xlati18 = (u_xlatb3.y) ? 2 : u_xlati18;
        u_xlati18 = (u_xlatb3.x) ? 1 : u_xlati18;
        u_xlat8.xyz = u_xlat16_2.xyz * _BorderColorsDynamicIndex(u_xlati18).xyz;
        u_xlat29 = u_xlat10_1.w * _BorderColorsDynamicIndex(u_xlati18).w;
        u_xlat16_8.xyz = u_xlat8.xyz;
        u_xlat16_29 = u_xlat29;
    }
    u_xlatb18 = u_xlatb30 || u_xlatb13;
    u_xlat3.xy = (-u_xlat7.zw) + vs_TEXCOORD2.xy;
    u_xlat1 = dot(u_xlat3.xy, u_xlat3.xy);
    u_xlat1 = sqrt(u_xlat1);
    u_xlat1 = u_xlat1 + (-_CornerRadiusesDynamicIndex(u_xlati27));
    u_xlat1 = u_xlat1 * u_xlat0.x + 0.5;
    u_xlat1 = clamp(u_xlat1, 0.0, 1.0);
    u_xlat1 = u_xlatb18 ? u_xlat1 : float(0.0);
    u_xlat19 = (-u_xlat5.z) + _CornerRadiusesDynamicIndex(u_xlati27);
    u_xlat27 = (-u_xlat6.z) + _CornerRadiusesDynamicIndex(u_xlati27);
    u_xlat28 = u_xlat19 / u_xlat27;
    u_xlat3.z = u_xlat28 * u_xlat3.y;
    u_xlat28 = dot(u_xlat3.xz, u_xlat3.xz);
    u_xlat28 = sqrt(u_xlat28);
    u_xlat28 = (-u_xlat19) + u_xlat28;
    u_xlat0.x = u_xlat28 * u_xlat0.x + 0.5;
    u_xlat0.x = clamp(u_xlat0.x, 0.0, 1.0);
    u_xlatb19 = 0.0<u_xlat19;
    u_xlatb27 = 0.0<u_xlat27;
    u_xlatb27 = u_xlatb27 && u_xlatb19;
    u_xlat0.x = (u_xlatb27) ? u_xlat0.x : 1.0;
    u_xlat0.x = u_xlatb18 ? u_xlat0.x : float(0.0);
    u_xlatb18 = u_xlat1==0.0;
    u_xlat27 = (-u_xlat1) + 1.0;
    u_xlat0.x = (u_xlatb18) ? u_xlat0.x : u_xlat27;
    u_xlat0.x = (u_xlatb9.x) ? u_xlat0.x : 1.0;
    u_xlat18 = u_xlat0.x * u_xlat16_29;
    u_xlat27 = (u_xlatb10) ? 0.0 : 1.0;
    u_xlat10_9.x = (u_xlatb9.x) ? 1.0 : u_xlat27;
    u_xlat0.z = u_xlat10_9.x * u_xlat18;
    u_xlat10_9.z = texture2D(_GUIClipTexture, vs_TEXCOORD1.xy).w;
    u_xlatb1 = _SrcBlend!=5;
    u_xlat0.xz = u_xlat10_9.xz * u_xlat0.xz;
    u_xlat0.x = u_xlat10_9.z * u_xlat0.x;
    u_xlat0.xyw = u_xlat0.xxx * u_xlat16_8.xyz;
    SV_Target0.xyz = (bool(u_xlatb1)) ? u_xlat0.xyw : u_xlat16_8.xyz;
    SV_Target0.w = u_xlat0.z;
    return;
}

#endif
