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
uniform 	vec4 _ShaderInfoTex_TexelSize;
uniform 	vec4 _TextureInfo[8];
uniform 	vec4 _Transforms[60];
in highp vec4 in_POSITION0;
in highp vec4 in_COLOR0;
in highp vec2 in_TEXCOORD0;
in highp vec4 in_TEXCOORD2;
in highp vec4 in_TEXCOORD3;
in highp vec4 in_TEXCOORD4;
in highp vec4 in_TEXCOORD5;
in highp vec4 in_TEXCOORD6;
in highp float in_TEXCOORD7;
out mediump vec4 vs_COLOR0;
out highp vec4 vs_TEXCOORD0;
out mediump vec4 vs_TEXCOORD1;
out mediump vec4 vs_TEXCOORD2;
out highp vec2 vs_TEXCOORD3;
out highp vec4 vs_TEXCOORD4;
vec4 u_xlat0;
int u_xlati0;
uint u_xlatu0;
vec4 u_xlat1;
ivec2 u_xlati1;
bvec4 u_xlatb1;
vec4 u_xlat2;
bvec4 u_xlatb2;
vec4 u_xlat3;
mediump float u_xlat16_3;
vec3 u_xlat5;
int u_xlati5;
vec2 u_xlat9;
void main()
{
    u_xlat0.xyz = in_TEXCOORD2.xzw * vec3(765.0, 255.0, 255.0);
    u_xlati0 = int(u_xlat0.x);
    u_xlati1.xy = ivec2(u_xlati0) + ivec2(1, 2);
    u_xlat9.x = dot(_Transforms[u_xlati0], in_POSITION0);
    u_xlat9.y = dot(_Transforms[u_xlati1.x], in_POSITION0);
    u_xlat0.x = dot(_Transforms[u_xlati1.y], in_POSITION0);
    u_xlat2 = u_xlat9.yyyy * hlslcc_mtx4x4unity_ObjectToWorld[1];
    vs_TEXCOORD0.zw = u_xlat9.xy;
    u_xlat1 = hlslcc_mtx4x4unity_ObjectToWorld[0] * u_xlat9.xxxx + u_xlat2;
    u_xlat1 = hlslcc_mtx4x4unity_ObjectToWorld[2] * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = u_xlat1 + hlslcc_mtx4x4unity_ObjectToWorld[3];
    u_xlat2 = u_xlat1.yyyy * hlslcc_mtx4x4unity_MatrixVP[1];
    u_xlat2 = hlslcc_mtx4x4unity_MatrixVP[0] * u_xlat1.xxxx + u_xlat2;
    u_xlat2 = hlslcc_mtx4x4unity_MatrixVP[2] * u_xlat1.zzzz + u_xlat2;
    gl_Position = hlslcc_mtx4x4unity_MatrixVP[3] * u_xlat1.wwww + u_xlat2;
    vs_COLOR0 = in_COLOR0;
    u_xlat0.x = (-in_TEXCOORD7) + _TextureInfo[2].x;
    u_xlati1.x = int((0.0<u_xlat0.x) ? 0xFFFFFFFFu : uint(0));
    u_xlati0 = int((u_xlat0.x<0.0) ? 0xFFFFFFFFu : uint(0));
    u_xlati0 = (-u_xlati1.x) + u_xlati0;
    u_xlati0 = max((-u_xlati0), u_xlati0);
    u_xlat0.x = float(u_xlati0);
    u_xlat0.x = (-u_xlat0.x) + 1.0;
    u_xlat1.x = (-in_TEXCOORD7) + _TextureInfo[4].x;
    u_xlati5 = int((0.0<u_xlat1.x) ? 0xFFFFFFFFu : uint(0));
    u_xlati1.x = int((u_xlat1.x<0.0) ? 0xFFFFFFFFu : uint(0));
    u_xlati1.x = (-u_xlati5) + u_xlati1.x;
    u_xlati1.x = max((-u_xlati1.x), u_xlati1.x);
    u_xlat1.x = float(u_xlati1.x);
    u_xlat1.x = (-u_xlat1.x) + 1.0;
    u_xlat0.x = u_xlat1.x * 2.0 + u_xlat0.x;
    u_xlat1.x = (-in_TEXCOORD7) + _TextureInfo[6].x;
    u_xlati5 = int((0.0<u_xlat1.x) ? 0xFFFFFFFFu : uint(0));
    u_xlati1.x = int((u_xlat1.x<0.0) ? 0xFFFFFFFFu : uint(0));
    u_xlati1.x = (-u_xlati5) + u_xlati1.x;
    u_xlati1.x = max((-u_xlati1.x), u_xlati1.x);
    u_xlat1.x = float(u_xlati1.x);
    u_xlat1.x = (-u_xlat1.x) + 1.0;
    u_xlat0.x = u_xlat1.x * 3.0 + u_xlat0.x;
    u_xlat16_3 = u_xlat0.x + u_xlat0.x;
    vs_TEXCOORD1.y = u_xlat0.x;
    u_xlatu0 = uint(u_xlat16_3);
    u_xlat1.xy = vec2(-1.0, -1.0) + _TextureInfo[int(u_xlatu0)].yz;
    u_xlat0.x = in_TEXCOORD3.x * 255.0;
    u_xlat0 = roundEven(u_xlat0.xyzz);
    u_xlat2 = (-u_xlat0.xxxx) + vec4(4.0, 3.0, 2.0, 1.0);
    u_xlatb2 = lessThan(abs(u_xlat2), vec4(9.99999975e-05, 9.99999975e-05, 9.99999975e-05, 9.99999975e-05));
    u_xlat3.x = u_xlatb2.x ? float(1.0) : 0.0;
    u_xlat3.y = u_xlatb2.y ? float(1.0) : 0.0;
    u_xlat3.z = u_xlatb2.z ? float(1.0) : 0.0;
    u_xlat3.w = u_xlatb2.w ? float(1.0) : 0.0;
;
    u_xlat1.xy = u_xlat3.yy * u_xlat1.xy + vec2(1.0, 1.0);
    vs_TEXCOORD0.xy = u_xlat1.xy * in_TEXCOORD0.xy;
    u_xlat1.xy = u_xlat3.zz + u_xlat3.wy;
    u_xlat0.x = u_xlat3.y + u_xlat1.x;
    u_xlat0.x = u_xlat3.x + u_xlat0.x;
    u_xlat0.x = min(u_xlat0.x, 1.0);
    u_xlat0.x = (-u_xlat0.x) + 1.0;
    u_xlat1.x = u_xlatb2.w ? float(2.0) : 0.0;
    u_xlat1.z = u_xlatb2.x ? float(4.0) : 0.0;
;
    u_xlat0.x = u_xlat0.x + u_xlat1.x;
    u_xlat0.x = u_xlat1.y * 3.0 + u_xlat0.x;
    u_xlat0.x = u_xlat1.z + u_xlat0.x;
    vs_TEXCOORD1.x = u_xlat0.x;
    u_xlatb1.xy = lessThan(vec4(0.0, 0.0, 0.0, 0.0), in_TEXCOORD3.zwzz).xy;
    u_xlat0.x = u_xlatb1.x ? 1.0 : float(0.0);
    u_xlat1.x = (u_xlatb1.x) ? 3.0 : 2.0;
    vs_TEXCOORD1.w = (u_xlatb1.y) ? u_xlat1.x : u_xlat0.x;
    u_xlat0.x = dot(in_TEXCOORD5.xy, vec2(65025.0, 255.0));
    vs_TEXCOORD1.z = (u_xlatb2.w) ? 1.0 : u_xlat0.x;
    u_xlat1 = u_xlat0.yyww * vec4(32.0, 32.0, 32.0, 32.0);
    u_xlatb1 = greaterThanEqual(u_xlat1, (-u_xlat1.yyww));
    u_xlat1.x = (u_xlatb1.x) ? float(32.0) : float(-32.0);
    u_xlat1.y = (u_xlatb1.y) ? float(0.03125) : float(-0.03125);
    u_xlat1.z = (u_xlatb1.z) ? float(32.0) : float(-32.0);
    u_xlat1.w = (u_xlatb1.w) ? float(0.03125) : float(-0.03125);
    u_xlat5.xz = u_xlat0.yw * u_xlat1.yw;
    u_xlat5.xz = fract(u_xlat5.xz);
    u_xlat0.xyz = (-u_xlat1.xzz) * u_xlat5.xzz + u_xlat0.yzw;
    u_xlat3 = in_TEXCOORD4 * vec4(8160.0, 2040.0, 8160.0, 2040.0);
    u_xlat0.xyz = u_xlat0.xyz * vec3(0.03125, 0.03125, 0.125) + u_xlat3.yww;
    u_xlat1.xy = u_xlat1.xz * u_xlat5.xz + u_xlat3.xz;
    u_xlat1.zw = u_xlat0.xy;
    u_xlat0.xy = u_xlat1.xz + vec2(0.5, 0.5);
    u_xlat1.xz = u_xlat1.yw + vec2(0.5, 0.5);
    u_xlat0.w = u_xlat1.y;
    u_xlat1.xy = u_xlat1.xz * _ShaderInfoTex_TexelSize.xy;
    vs_TEXCOORD3.xy = (u_xlatb2.w) ? u_xlat0.wz : u_xlat1.xy;
    vs_TEXCOORD4.x = (u_xlatb2.w) ? in_TEXCOORD3.y : in_TEXCOORD6.x;
    u_xlat0.zw = u_xlat0.xy * _ShaderInfoTex_TexelSize.xy;
    u_xlat0.x = in_TEXCOORD2.y * 255.0;
    u_xlat0.y = 0.0;
    vs_TEXCOORD2 = u_xlat0;
    vs_TEXCOORD4.yzw = in_TEXCOORD6.yzw;
    return;
}

#endif
#ifdef FRAGMENT
#version 300 es
#ifdef GL_EXT_shader_texture_lod
#extension GL_EXT_shader_texture_lod : enable
#endif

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
uniform 	vec4 _GradientSettingsTex_TexelSize;
uniform 	vec4 _ShaderInfoTex_TexelSize;
uniform 	vec4 _TextureInfo[8];
uniform 	vec4 _ClipRects[20];
UNITY_LOCATION(0) uniform highp sampler2D _ShaderInfoTex;
UNITY_LOCATION(1) uniform mediump sampler2D _Texture0;
UNITY_LOCATION(2) uniform mediump sampler2D _Texture1;
UNITY_LOCATION(3) uniform mediump sampler2D _Texture2;
UNITY_LOCATION(4) uniform mediump sampler2D _Texture3;
UNITY_LOCATION(5) uniform mediump sampler2D _GradientSettingsTex;
in mediump vec4 vs_COLOR0;
in highp vec4 vs_TEXCOORD0;
in mediump vec4 vs_TEXCOORD1;
in mediump vec4 vs_TEXCOORD2;
in highp vec2 vs_TEXCOORD3;
in highp vec4 vs_TEXCOORD4;
layout(location = 0) out mediump vec4 SV_Target0;
vec3 u_xlat0;
uint u_xlatu0;
bvec2 u_xlatb0;
vec4 u_xlat1;
mediump vec4 u_xlat16_1;
vec4 u_xlat2;
mediump vec4 u_xlat16_2;
bool u_xlatb2;
vec4 u_xlat3;
mediump vec4 u_xlat16_3;
int u_xlati3;
bvec3 u_xlatb3;
vec4 u_xlat4;
bvec2 u_xlatb4;
vec4 u_xlat5;
mediump vec2 u_xlat16_6;
vec3 u_xlat7;
float u_xlat8;
uint u_xlatu8;
mediump float u_xlat16_9;
vec3 u_xlat10;
vec3 u_xlat11;
mediump vec2 u_xlat16_11;
bool u_xlatb11;
vec2 u_xlat12;
bool u_xlatb12;
bool u_xlatb13;
float u_xlat16;
bool u_xlatb16;
vec2 u_xlat17;
vec2 u_xlat19;
vec2 u_xlat20;
bool u_xlatb20;
float u_xlat24;
bool u_xlatb24;
float u_xlat27;
uint u_xlatu27;
bool u_xlatb27;
float u_xlat28;
bool u_xlatb28;
void main()
{
    u_xlatb0.x = vs_TEXCOORD1.w>=2.0;
    u_xlat8 = vs_TEXCOORD1.w + -2.0;
    u_xlat16_1.x = (u_xlatb0.x) ? u_xlat8 : vs_TEXCOORD1.w;
    u_xlat16_9 = vs_TEXCOORD1.y + vs_TEXCOORD1.y;
    u_xlatu8 = uint(u_xlat16_9);
    u_xlat16 = textureLod(_ShaderInfoTex, vs_TEXCOORD2.zw, 0.0).w;
    u_xlatb24 = vs_TEXCOORD1.x!=2.0;
    u_xlatb2 = 0.0==_TextureInfo[int(u_xlatu8)].w;
    u_xlatb24 = u_xlatb24 || u_xlatb2;
    u_xlatb24 = u_xlatb24 && u_xlatb0.x;
    if(u_xlatb24){
        u_xlat2 = textureLod(_ShaderInfoTex, vs_TEXCOORD3.xy, 0.0);
        u_xlat16_2 = u_xlat2.wxyz;
    } else {
        u_xlat16_2.x = u_xlat16 * vs_COLOR0.w;
        u_xlat16_2.yzw = vs_COLOR0.xyz;
    }
    u_xlatb24 = vs_TEXCOORD1.x==1.0;
    if(u_xlatb24){
        u_xlatb24 = vec4(0.0, 0.0, 0.0, 0.0)!=vec4(u_xlat16_1.x);
        if(u_xlatb24){
            u_xlatb3.xy = lessThan(vec4(-9999.0, -9999.0, 0.0, 0.0), vs_TEXCOORD4.xzxx).xy;
            if(u_xlatb3.x){
                u_xlat24 = dot(vs_TEXCOORD4.xy, vs_TEXCOORD4.xy);
                u_xlat24 = sqrt(u_xlat24);
                u_xlat24 = u_xlat24 + -1.0;
                u_xlat4.x = dFdx(u_xlat24);
                u_xlat4.y = dFdy(u_xlat24);
                u_xlat3.x = dot(u_xlat4.xy, u_xlat4.xy);
                u_xlat3.x = sqrt(u_xlat3.x);
                u_xlat24 = u_xlat24 / u_xlat3.x;
                u_xlat24 = (-u_xlat24) + 0.5;
                u_xlat24 = clamp(u_xlat24, 0.0, 1.0);
            } else {
                u_xlat24 = 1.0;
            }
            if(u_xlatb3.y){
                u_xlat3.x = dot(vs_TEXCOORD4.zw, vs_TEXCOORD4.zw);
                u_xlat3.x = sqrt(u_xlat3.x);
                u_xlat3.x = u_xlat3.x + -1.0;
                u_xlat4.x = dFdx(u_xlat3.x);
                u_xlat4.y = dFdy(u_xlat3.x);
                u_xlat11.x = dot(u_xlat4.xy, u_xlat4.xy);
                u_xlat11.x = sqrt(u_xlat11.x);
                u_xlat3.x = u_xlat3.x / u_xlat11.x;
                u_xlat3.x = (-u_xlat3.x) + 0.5;
                u_xlat3.x = clamp(u_xlat3.x, 0.0, 1.0);
                u_xlat3.x = (-u_xlat3.x) + 1.0;
                u_xlat24 = u_xlat24 * u_xlat3.x;
            }
        } else {
            u_xlat24 = 1.0;
        }
    } else {
        u_xlatb3.x = vs_TEXCOORD1.x==3.0;
        if(u_xlatb3.x){
            u_xlatb3.x = vs_TEXCOORD1.y<2.0;
            if(u_xlatb3.x){
                u_xlatb3.x = vs_TEXCOORD1.y<1.0;
                if(u_xlatb3.x){
                    u_xlat16_3 = texture(_Texture0, vs_TEXCOORD0.xy);
                } else {
                    u_xlat16_3 = texture(_Texture1, vs_TEXCOORD0.xy);
                }
            } else {
                u_xlatb4.x = vs_TEXCOORD1.y<3.0;
                if(u_xlatb4.x){
                    u_xlat16_3 = texture(_Texture2, vs_TEXCOORD0.xy);
                } else {
                    u_xlat16_3 = texture(_Texture3, vs_TEXCOORD0.xy);
                }
            }
            u_xlat3 = u_xlat16_2.yzwx * u_xlat16_3;
            u_xlatb4.x = vec4(0.0, 0.0, 0.0, 0.0)!=vec4(u_xlat16_1.x);
            if(u_xlatb4.x){
                u_xlatb4.xy = lessThan(vec4(-9999.0, -9999.0, 0.0, 0.0), vs_TEXCOORD4.xzxx).xy;
                if(u_xlatb4.x){
                    u_xlat4.x = dot(vs_TEXCOORD4.xy, vs_TEXCOORD4.xy);
                    u_xlat4.x = sqrt(u_xlat4.x);
                    u_xlat4.x = u_xlat4.x + -1.0;
                    u_xlat5.x = dFdx(u_xlat4.x);
                    u_xlat5.y = dFdy(u_xlat4.x);
                    u_xlat20.x = dot(u_xlat5.xy, u_xlat5.xy);
                    u_xlat20.x = sqrt(u_xlat20.x);
                    u_xlat4.x = u_xlat4.x / u_xlat20.x;
                    u_xlat24 = (-u_xlat4.x) + 0.5;
                    u_xlat24 = clamp(u_xlat24, 0.0, 1.0);
                } else {
                    u_xlat24 = 1.0;
                }
                if(u_xlatb4.y){
                    u_xlat4.x = dot(vs_TEXCOORD4.zw, vs_TEXCOORD4.zw);
                    u_xlat4.x = sqrt(u_xlat4.x);
                    u_xlat4.x = u_xlat4.x + -1.0;
                    u_xlat5.x = dFdx(u_xlat4.x);
                    u_xlat5.y = dFdy(u_xlat4.x);
                    u_xlat12.x = dot(u_xlat5.xy, u_xlat5.xy);
                    u_xlat12.x = sqrt(u_xlat12.x);
                    u_xlat4.x = u_xlat4.x / u_xlat12.x;
                    u_xlat4.x = (-u_xlat4.x) + 0.5;
                    u_xlat4.x = clamp(u_xlat4.x, 0.0, 1.0);
                    u_xlat4.x = (-u_xlat4.x) + 1.0;
                    u_xlat24 = u_xlat24 * u_xlat4.x;
                }
            } else {
                u_xlat24 = 1.0;
            }
            u_xlat16_2 = u_xlat3.wxyz;
        } else {
            u_xlatb3.x = vs_TEXCOORD1.x==2.0;
            if(u_xlatb3.x){
                u_xlatb3.x = vs_TEXCOORD1.y<2.0;
                if(u_xlatb3.x){
                    u_xlatb11 = vs_TEXCOORD1.y<1.0;
                    if(u_xlatb11){
                        u_xlat16_11.x = texture(_Texture0, vs_TEXCOORD0.xy).w;
                    } else {
                        u_xlat16_11.x = texture(_Texture1, vs_TEXCOORD0.xy).w;
                    }
                } else {
                    u_xlatb27 = vs_TEXCOORD1.y<3.0;
                    if(u_xlatb27){
                        u_xlat16_11.x = texture(_Texture2, vs_TEXCOORD0.xy).w;
                    } else {
                        u_xlat16_11.x = texture(_Texture3, vs_TEXCOORD0.xy).w;
                    }
                }
                u_xlatb27 = 0.0<_TextureInfo[int(u_xlatu8)].w;
                if(u_xlatb27){
                    u_xlat1 = vs_TEXCOORD3.xyxy + vec4(0.5, 3.5, 0.5, 1.5);
                    u_xlat1 = u_xlat1 * _ShaderInfoTex_TexelSize.xyxy;
                    u_xlat4 = textureLod(_ShaderInfoTex, u_xlat1.xy, 0.0);
                    u_xlat27 = -1.5 + _TextureInfo[int(u_xlatu8)].w;
                    u_xlat4 = vec4(u_xlat27) * u_xlat4;
                    u_xlat5.y = u_xlat4.w * 0.25;
                    u_xlat16_6.x = vs_TEXCOORD1.y * 2.0 + 1.0;
                    u_xlatu27 = uint(u_xlat16_6.x);
                    u_xlat7.xy = u_xlat4.xy * _TextureInfo[int(u_xlatu8)].yy + vs_TEXCOORD0.xy;
                    if(u_xlatb3.x){
                        u_xlatb3.x = vs_TEXCOORD1.y<1.0;
                        if(u_xlatb3.x){
                            u_xlat16_11.y = texture(_Texture0, u_xlat7.xy).w;
                        } else {
                            u_xlat16_11.y = texture(_Texture1, u_xlat7.xy).w;
                        }
                    } else {
                        u_xlatb3.x = vs_TEXCOORD1.y<3.0;
                        if(u_xlatb3.x){
                            u_xlat16_11.y = texture(_Texture2, u_xlat7.xy).w;
                        } else {
                            u_xlat16_11.y = texture(_Texture3, u_xlat7.xy).w;
                        }
                    }
                    u_xlat5.x = (-u_xlat5.y);
                    u_xlat5.z = 0.0;
                    u_xlat5.xyz = u_xlat5.xyz + vs_TEXCOORD4.xxx;
                    u_xlat3.x = dFdx(vs_TEXCOORD0.y);
                    u_xlat28 = dFdy(vs_TEXCOORD0.y);
                    u_xlat3.x = abs(u_xlat3.x) + abs(u_xlat28);
                    u_xlat7.xyz = u_xlat16_11.xxy + vec3(-0.5, -0.5, -0.5);
                    u_xlat5.xyz = u_xlat7.xyz * _TextureInfo[int(u_xlatu8)].www + u_xlat5.xyz;
                    u_xlat5.xyz = u_xlat5.xyz + u_xlat5.xyz;
                    u_xlat4.x = float(0.0);
                    u_xlat4.y = float(0.0);
                    u_xlat3.xzw = _TextureInfo[int(u_xlatu27)].yyy * u_xlat3.xxx + u_xlat4.xyz;
                    u_xlat3.xzw = u_xlat5.xyz / u_xlat3.xzw;
                    u_xlat3.xzw = u_xlat3.xzw + vec3(0.5, 0.5, 0.5);
                    u_xlat3.xzw = clamp(u_xlat3.xzw, 0.0, 1.0);
                    if(u_xlatb0.x){
                        u_xlat4.xy = vs_TEXCOORD3.xy + vec2(0.5, 0.5);
                        u_xlat4.xy = u_xlat4.xy * _ShaderInfoTex_TexelSize.xy;
                        u_xlat4 = textureLod(_ShaderInfoTex, u_xlat4.xy, 0.0);
                        u_xlat5.w = u_xlat16 * u_xlat4.w;
                    } else {
                        u_xlat4.xyz = u_xlat16_2.yzw;
                        u_xlat5.w = u_xlat16_2.x;
                    }
                    u_xlat5.xyz = u_xlat4.xyz * u_xlat5.www;
                    u_xlat1 = textureLod(_ShaderInfoTex, u_xlat1.zw, 0.0);
                    u_xlat4.w = u_xlat16 * u_xlat1.w;
                    u_xlat4.xyz = u_xlat1.xyz * u_xlat4.www;
                    u_xlat7.xy = (-u_xlat3.xz) + vec2(1.0, 1.0);
                    u_xlat1 = u_xlat4 * u_xlat7.xxxx;
                    u_xlat1 = u_xlat3.zzzz * u_xlat1;
                    u_xlat1 = u_xlat5 * u_xlat3.xxxx + u_xlat1;
                    u_xlat3.xz = vs_TEXCOORD3.xy + vec2(0.5, 2.5);
                    u_xlat3.xz = u_xlat3.xz * _ShaderInfoTex_TexelSize.xy;
                    u_xlat4 = textureLod(_ShaderInfoTex, u_xlat3.xz, 0.0);
                    u_xlat0.x = u_xlat16 * u_xlat4.w;
                    u_xlat5.w = u_xlat3.w * u_xlat0.x;
                    u_xlat5.xyz = u_xlat4.xyz * u_xlat5.www;
                    u_xlat4 = u_xlat7.xxxx * u_xlat5;
                    u_xlat1 = u_xlat4 * u_xlat7.yyyy + u_xlat1;
                    u_xlatb0.x = 0.0<u_xlat1.w;
                    u_xlat0.x = (u_xlatb0.x) ? u_xlat1.w : 1.0;
                    u_xlat10.xyz = u_xlat1.xyz / u_xlat0.xxx;
                    u_xlat16_2.yzw = u_xlat10.xyz;
                    u_xlat16_2.x = u_xlat1.w;
                } else {
                    u_xlat2.x = u_xlat16_2.x * u_xlat16_11.x;
                    u_xlat16_2.x = u_xlat2.x;
                }
            } else {
                u_xlat1.y = vs_TEXCOORD1.z + 0.5;
                u_xlat1.x = float(0.5);
                u_xlat17.y = float(0.0);
                u_xlat0.xz = u_xlat1.xy * _GradientSettingsTex_TexelSize.xy;
                u_xlat16_3 = textureLod(_GradientSettingsTex, u_xlat0.xz, 0.0);
                u_xlatb3.x = 0.0<u_xlat16_3.x;
                u_xlat19.xy = u_xlat16_3.zw + vec2(-0.5, -0.5);
                u_xlat19.xy = u_xlat19.xy + u_xlat19.xy;
                u_xlat4.xy = vs_TEXCOORD0.xy + vec2(-0.5, -0.5);
                u_xlat4.xy = u_xlat4.xy * vec2(2.0, 2.0) + (-u_xlat19.xy);
                u_xlat20.x = dot(u_xlat4.xy, u_xlat4.xy);
                u_xlat20.x = inversesqrt(u_xlat20.x);
                u_xlat20.xy = u_xlat20.xx * u_xlat4.xy;
                u_xlat5.x = dot((-u_xlat19.xy), u_xlat20.xy);
                u_xlat19.x = dot(u_xlat19.xy, u_xlat19.xy);
                u_xlat19.x = (-u_xlat5.x) * u_xlat5.x + u_xlat19.x;
                u_xlat19.x = (-u_xlat19.x) + 1.0;
                u_xlat19.x = sqrt(u_xlat19.x);
                u_xlat27 = (-u_xlat19.x) + u_xlat5.x;
                u_xlat19.x = u_xlat19.x + u_xlat5.x;
                u_xlat5.x = min(u_xlat19.x, u_xlat27);
                u_xlatb13 = u_xlat5.x<0.0;
                u_xlat19.x = max(u_xlat19.x, u_xlat27);
                u_xlat19.x = (u_xlatb13) ? u_xlat19.x : u_xlat5.x;
                u_xlat19.xy = u_xlat19.xx * u_xlat20.xy;
                u_xlatb20 = 9.99999975e-05>=abs(u_xlat19.x);
                u_xlatb28 = 9.99999975e-05<abs(u_xlat19.y);
                u_xlat19.xy = u_xlat4.xy / u_xlat19.xy;
                u_xlat27 = u_xlatb28 ? u_xlat19.y : float(0.0);
                u_xlat12.x = (u_xlatb20) ? u_xlat27 : u_xlat19.x;
                u_xlat12.y = 0.0;
                u_xlat4.yz = (u_xlatb3.x) ? u_xlat12.xy : vs_TEXCOORD0.xy;
                u_xlat16_6.x = u_xlat16_3.y * 255.0;
                u_xlat16_6.x = roundEven(u_xlat16_6.x);
                u_xlati3 = int(u_xlat16_6.x);
                u_xlatb11 = u_xlat4.y>=(-u_xlat4.y);
                u_xlat19.x = fract(abs(u_xlat4.y));
                u_xlat11.x = (u_xlatb11) ? u_xlat19.x : (-u_xlat19.x);
                u_xlat11.x = (u_xlati3 != 0) ? u_xlat4.y : u_xlat11.x;
                u_xlatb3.xz = equal(ivec4(u_xlati3), ivec4(1, 0, 2, 0)).xz;
                u_xlat27 = u_xlat11.x;
                u_xlat27 = clamp(u_xlat27, 0.0, 1.0);
                u_xlat3.x = (u_xlatb3.x) ? u_xlat27 : u_xlat11.x;
                u_xlat11.x = u_xlat3.x * 0.5;
                u_xlatb27 = u_xlat11.x>=(-u_xlat11.x);
                u_xlat11.x = fract(abs(u_xlat11.x));
                u_xlat11.x = (u_xlatb27) ? u_xlat11.x : (-u_xlat11.x);
                u_xlat27 = u_xlat11.x + u_xlat11.x;
                u_xlatb11 = 0.5<u_xlat11.x;
                u_xlatb12 = u_xlat27>=(-u_xlat27);
                u_xlat28 = fract(abs(u_xlat27));
                u_xlat12.x = (u_xlatb12) ? u_xlat28 : (-u_xlat28);
                u_xlat12.x = (-u_xlat12.x) + 1.0;
                u_xlat11.x = (u_xlatb11) ? u_xlat12.x : u_xlat27;
                u_xlat4.x = (u_xlatb3.z) ? u_xlat11.x : u_xlat3.x;
                u_xlat17.x = _GradientSettingsTex_TexelSize.x;
                u_xlat3.xy = u_xlat1.xy * _GradientSettingsTex_TexelSize.xy + u_xlat17.xy;
                u_xlat16_3 = textureLod(_GradientSettingsTex, u_xlat3.xy, 0.0);
                u_xlat11.xz = u_xlat16_3.yw * vec2(255.0, 255.0);
                u_xlat16_6.xy = u_xlat16_3.xz * vec2(65025.0, 65025.0) + u_xlat11.xz;
                u_xlat3.xy = u_xlat16_6.xy + vec2(0.5, 0.5);
                u_xlat0.xz = u_xlat17.xy * vec2(2.0, 2.0) + u_xlat0.xz;
                u_xlat16_1 = textureLod(_GradientSettingsTex, u_xlat0.xz, 0.0);
                u_xlat0.xz = u_xlat16_1.yw * vec2(255.0, 255.0);
                u_xlat16_6.xy = u_xlat16_1.xz * vec2(65025.0, 65025.0) + u_xlat0.xz;
                u_xlat0.xz = u_xlat3.xy * _TextureInfo[int(u_xlatu8)].yz;
                u_xlat3.xy = u_xlat16_6.xy * _TextureInfo[int(u_xlatu8)].yz;
                u_xlat0.xy = u_xlat4.xz * u_xlat3.xy + u_xlat0.xz;
                u_xlatb16 = vs_TEXCOORD1.y<2.0;
                if(u_xlatb16){
                    u_xlatb16 = vs_TEXCOORD1.y<1.0;
                    if(u_xlatb16){
                        u_xlat16_1 = texture(_Texture0, u_xlat0.xy);
                    } else {
                        u_xlat16_1 = texture(_Texture1, u_xlat0.xy);
                    }
                } else {
                    u_xlatb16 = vs_TEXCOORD1.y<3.0;
                    if(u_xlatb16){
                        u_xlat16_1 = texture(_Texture2, u_xlat0.xy);
                    } else {
                        u_xlat16_1 = texture(_Texture3, u_xlat0.xy);
                    }
                }
                u_xlat1 = u_xlat16_2.yzwx * u_xlat16_1;
                u_xlat16_2 = u_xlat1.wxyz;
            }
            u_xlat24 = 1.0;
        }
    }
    u_xlatu0 = uint(vs_TEXCOORD2.x);
    u_xlat0.xy = vs_TEXCOORD0.zw * _ClipRects[int(u_xlatu0)].xy + _ClipRects[int(u_xlatu0)].zw;
    u_xlatb0.xy = lessThan(abs(u_xlat0.xyxx), vec4(1.00010002, 1.00010002, 0.0, 0.0)).xy;
    u_xlatb0.x = u_xlatb0.x && u_xlatb0.y;
    u_xlat0.x = u_xlatb0.x ? 1.0 : float(0.0);
    u_xlat8 = u_xlat0.x * u_xlat24;
    u_xlat0.x = u_xlat24 * u_xlat0.x + -0.00300000003;
    u_xlatb0.x = u_xlat0.x<0.0;
    if(u_xlatb0.x){discard;}
    u_xlat0.x = u_xlat8 * u_xlat16_2.x;
    SV_Target0.xyz = u_xlat16_2.yzw;
    SV_Target0.w = u_xlat0.x;
    return;
}

#endif
