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
uniform 	vec4 _TextureInfo[16];
UNITY_LOCATION(8) uniform highp sampler2D _ShaderInfoTex;
in highp vec4 in_POSITION0;
in highp vec4 in_COLOR0;
in highp vec2 in_TEXCOORD0;
in highp vec4 in_TEXCOORD1;
in highp vec4 in_TEXCOORD2;
in highp vec4 in_TEXCOORD3;
in highp vec4 in_TEXCOORD4;
in highp vec4 in_TEXCOORD5;
in highp vec4 in_TEXCOORD6;
in highp float in_TEXCOORD7;
out mediump vec4 vs_COLOR0;
out highp vec4 vs_TEXCOORD0;
flat out mediump vec4 vs_TEXCOORD1;
flat out highp vec2 vs_TEXCOORD3;
out highp vec4 vs_TEXCOORD4;
vec4 u_xlat0;
vec4 u_xlat1;
int u_xlati1;
bvec4 u_xlatb1;
vec4 u_xlat2;
uint u_xlatu2;
bvec2 u_xlatb2;
vec4 u_xlat3;
vec4 u_xlat4;
vec4 u_xlat5;
vec4 u_xlat6;
bvec4 u_xlatb6;
vec4 u_xlat7;
mediump vec2 u_xlat16_8;
mediump float u_xlat16_9;
vec3 u_xlat10;
vec3 u_xlat11;
uint u_xlatu11;
vec3 u_xlat12;
vec3 u_xlat13;
mediump vec3 u_xlat16_18;
float u_xlat20;
vec2 u_xlat24;
mediump vec2 u_xlat16_28;
float u_xlat31;
void main()
{
    u_xlat0 = in_TEXCOORD2.xzwy * vec4(255.0, 255.0, 255.0, 255.0);
    u_xlat0 = roundEven(u_xlat0);
    u_xlat1 = u_xlat0 * vec4(32.0, 32.0, 32.0, 32.0);
    u_xlatb1 = greaterThanEqual(u_xlat1, (-u_xlat1));
    u_xlat2.x = (u_xlatb1.x) ? float(32.0) : float(-32.0);
    u_xlat2.y = (u_xlatb1.x) ? float(0.03125) : float(-0.03125);
    u_xlat2.z = (u_xlatb1.y) ? float(32.0) : float(-32.0);
    u_xlat2.w = (u_xlatb1.y) ? float(0.03125) : float(-0.03125);
    u_xlat1.xy = u_xlat0.xy * u_xlat2.yw;
    u_xlat1.xy = fract(u_xlat1.xy);
    u_xlat12.xz = u_xlat1.xy * u_xlat2.xz;
    u_xlat0.xy = (-u_xlat2.xz) * u_xlat1.xy + u_xlat0.xy;
    u_xlat1.x = in_TEXCOORD1.x * 8160.0 + u_xlat12.x;
    u_xlat0.xy = u_xlat0.xy * vec2(0.09375, 0.03125);
    u_xlat1.y = in_TEXCOORD1.y * 2040.0 + u_xlat0.x;
    u_xlat3 = u_xlat1.xyxy + vec4(0.5, 0.5, 0.5, 1.5);
    u_xlat3 = u_xlat3 * _ShaderInfoTex_TexelSize.xyxy;
    u_xlat1.xy = u_xlat1.xy + vec2(0.5, 2.5);
    u_xlat1.xy = u_xlat1.xy * _ShaderInfoTex_TexelSize.xy;
    u_xlat4 = textureLod(_ShaderInfoTex, u_xlat3.xy, 0.0);
    u_xlat3 = textureLod(_ShaderInfoTex, u_xlat3.zw, 0.0);
    u_xlat5 = textureLod(_ShaderInfoTex, u_xlat1.xy, 0.0);
    u_xlat0.x = in_TEXCOORD3.x * 255.0;
    u_xlat0.x = roundEven(u_xlat0.x);
    u_xlat6 = (-u_xlat0.xxxx) + vec4(4.0, 3.0, 2.0, 1.0);
    u_xlatb6 = lessThan(abs(u_xlat6), vec4(9.99999975e-05, 9.99999975e-05, 9.99999975e-05, 9.99999975e-05));
    u_xlat7.x = u_xlatb6.x ? float(1.0) : 0.0;
    u_xlat7.y = u_xlatb6.y ? float(1.0) : 0.0;
    u_xlat7.z = u_xlatb6.z ? float(1.0) : 0.0;
    u_xlat7.w = u_xlatb6.w ? float(1.0) : 0.0;
;
    u_xlat1.xy = u_xlat7.zz + u_xlat7.wy;
    u_xlat0.x = u_xlat7.y + u_xlat1.x;
    u_xlat0.x = u_xlat7.x + u_xlat0.x;
    u_xlat0.x = min(u_xlat0.x, 1.0);
    u_xlat0.x = (-u_xlat0.x) + 1.0;
    u_xlat24.x = dot(u_xlat4, in_POSITION0);
    u_xlat24.y = dot(u_xlat3, in_POSITION0);
    u_xlat1.x = dot(u_xlat5, in_POSITION0);
    u_xlat3 = u_xlat24.yyyy * hlslcc_mtx4x4unity_ObjectToWorld[1];
    u_xlat3 = hlslcc_mtx4x4unity_ObjectToWorld[0] * u_xlat24.xxxx + u_xlat3;
    u_xlat3 = hlslcc_mtx4x4unity_ObjectToWorld[2] * u_xlat1.xxxx + u_xlat3;
    u_xlat3 = u_xlat3 + hlslcc_mtx4x4unity_ObjectToWorld[3];
    u_xlat5 = u_xlat3.yyyy * hlslcc_mtx4x4unity_MatrixVP[1];
    u_xlat5 = hlslcc_mtx4x4unity_MatrixVP[0] * u_xlat3.xxxx + u_xlat5;
    u_xlat5 = hlslcc_mtx4x4unity_MatrixVP[2] * u_xlat3.zzzz + u_xlat5;
    gl_Position = hlslcc_mtx4x4unity_MatrixVP[3] * u_xlat3.wwww + u_xlat5;
    u_xlat16_8.y = 0.0;
    u_xlat16_28.x = float(0.0);
    u_xlat16_28.y = float(0.0);
    u_xlati1 = 0;
    while(true){
        u_xlatb2.x = u_xlat16_28.y>=7.0;
        u_xlati1 = 0;
        if(u_xlatb2.x){break;}
        u_xlat16_9 = u_xlat16_28.y + u_xlat16_28.y;
        u_xlatu2 = uint(u_xlat16_9);
        u_xlatb2.x = in_TEXCOORD7==_TextureInfo[int(u_xlatu2)].x;
        if(u_xlatb2.x){
            u_xlat16_28.x = u_xlat16_28.y;
            u_xlati1 = int(0xFFFFFFFFu);
            break;
        }
        u_xlat16_8.x = u_xlat16_28.y + 1.0;
        u_xlat16_28.xy = u_xlat16_8.yx;
        u_xlatb1.x = u_xlatb2.x;
    }
    u_xlat16_8.x = (u_xlati1 != 0) ? u_xlat16_28.x : 7.0;
    u_xlat2.x = u_xlatb6.w ? float(2.0) : 0.0;
    u_xlat2.y = u_xlatb6.x ? float(4.0) : 0.0;
;
    u_xlat0.x = u_xlat0.x + u_xlat2.x;
    u_xlat0.x = u_xlat1.y * 3.0 + u_xlat0.x;
    u_xlat0.x = u_xlat2.y + u_xlat0.x;
    u_xlat1.x = dot(in_TEXCOORD5.xy, vec2(65025.0, 255.0));
    u_xlatb2.xy = lessThan(vec4(0.0, 0.0, 0.0, 0.0), in_TEXCOORD3.zwzz).xy;
    u_xlat11.x = u_xlatb2.x ? 1.0 : float(0.0);
    u_xlat2.x = (u_xlatb2.x) ? 3.0 : 2.0;
    vs_TEXCOORD1.w = (u_xlatb2.y) ? u_xlat2.x : u_xlat11.x;
    u_xlat16_18.x = u_xlat16_8.x + u_xlat16_8.x;
    u_xlatu11 = uint(u_xlat16_18.x);
    u_xlat2.xz = vec2(-1.0, -1.0) + _TextureInfo[int(u_xlatu11)].yz;
    u_xlat2.xz = u_xlat7.yy * u_xlat2.xz + vec2(1.0, 1.0);
    vs_TEXCOORD0.xy = u_xlat2.xz * in_TEXCOORD0.xy;
    u_xlat3.x = in_TEXCOORD4.x * 8160.0 + u_xlat12.z;
    u_xlat3.y = in_TEXCOORD4.y * 2040.0 + u_xlat0.y;
    u_xlat2.xz = u_xlat3.xy + vec2(0.5, 0.5);
    u_xlat2.xz = u_xlat2.xz * _ShaderInfoTex_TexelSize.xy;
    u_xlat3.x = (u_xlatb1.z) ? float(32.0) : float(-32.0);
    u_xlat3.y = (u_xlatb1.z) ? float(0.03125) : float(-0.03125);
    u_xlat3.z = (u_xlatb1.w) ? float(32.0) : float(-32.0);
    u_xlat3.w = (u_xlatb1.w) ? float(0.03125) : float(-0.03125);
    u_xlat11.xyz = u_xlat0.zwz * u_xlat3.ywy;
    u_xlat11.xyz = fract(u_xlat11.xyz);
    u_xlat13.xz = u_xlat11.yz * u_xlat3.zx;
    u_xlat10.xyz = (-u_xlat3.xzx) * u_xlat11.xyz + u_xlat0.zwz;
    u_xlat10.xyz = u_xlat10.xyz * vec3(0.03125, 0.03125, 0.125);
    u_xlat5.x = in_TEXCOORD4.z * 8160.0 + u_xlat13.z;
    u_xlat5.yz = in_TEXCOORD4.ww * vec2(2040.0, 2040.0) + u_xlat10.xz;
    u_xlat10.xz = u_xlat5.xy + vec2(0.5, 0.5);
    u_xlat10.xz = u_xlat10.xz * _ShaderInfoTex_TexelSize.xy;
    if(u_xlatb2.y){
        u_xlat7 = textureLod(_ShaderInfoTex, u_xlat10.xz, 0.0);
        u_xlat16_18.xyz = u_xlat7.xyz;
        u_xlat16_9 = u_xlat7.w;
    } else {
        u_xlat16_18.xyz = in_COLOR0.xyz;
        u_xlat16_9 = in_COLOR0.w;
    }
    u_xlat3.x = in_TEXCOORD1.z * 8160.0 + u_xlat13.x;
    u_xlat3.y = in_TEXCOORD1.w * 2040.0 + u_xlat10.y;
    u_xlat11.xy = u_xlat3.xy + vec2(0.5, 0.5);
    u_xlat11.xy = u_xlat11.xy * _ShaderInfoTex_TexelSize.xy;
    u_xlat20 = textureLod(_ShaderInfoTex, u_xlat2.xz, 0.0).w;
    u_xlat31 = u_xlat20 * u_xlat16_9;
    vs_TEXCOORD1.z = (u_xlatb6.w) ? u_xlat20 : u_xlat1.x;
    vs_TEXCOORD3.xy = (u_xlatb6.w) ? u_xlat5.xz : u_xlat10.xz;
    u_xlat2 = textureLod(_ShaderInfoTex, u_xlat11.xy, 0.0);
    vs_TEXCOORD0.zw = u_xlat24.xy * u_xlat2.xy + u_xlat2.zw;
    vs_TEXCOORD4.x = (u_xlatb6.w) ? in_TEXCOORD3.y : in_TEXCOORD6.x;
    vs_COLOR0.xyz = u_xlat16_18.xyz;
    vs_COLOR0.w = u_xlat31;
    vs_TEXCOORD1.x = u_xlat0.x;
    vs_TEXCOORD1.y = u_xlat16_8.x;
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
uniform 	vec4 _TextureInfo[16];
UNITY_LOCATION(0) uniform mediump sampler2D _Texture0;
UNITY_LOCATION(1) uniform mediump sampler2D _Texture1;
UNITY_LOCATION(2) uniform mediump sampler2D _Texture2;
UNITY_LOCATION(3) uniform mediump sampler2D _Texture3;
UNITY_LOCATION(4) uniform mediump sampler2D _Texture4;
UNITY_LOCATION(5) uniform mediump sampler2D _Texture5;
UNITY_LOCATION(6) uniform mediump sampler2D _Texture6;
UNITY_LOCATION(7) uniform mediump sampler2D _Texture7;
UNITY_LOCATION(8) uniform highp sampler2D _ShaderInfoTex;
UNITY_LOCATION(9) uniform mediump sampler2D _GradientSettingsTex;
in mediump vec4 vs_COLOR0;
in highp vec4 vs_TEXCOORD0;
flat in mediump vec4 vs_TEXCOORD1;
flat in highp vec2 vs_TEXCOORD3;
in highp vec4 vs_TEXCOORD4;
layout(location = 0) out mediump vec4 SV_Target0;
vec4 u_xlat0;
bvec3 u_xlatb0;
mediump float u_xlat16_1;
vec4 u_xlat2;
mediump vec4 u_xlat16_2;
bool u_xlatb2;
float u_xlat3;
mediump float u_xlat16_3;
vec4 u_xlat4;
mediump vec4 u_xlat16_4;
int u_xlati4;
bvec3 u_xlatb4;
vec4 u_xlat5;
vec4 u_xlat6;
vec3 u_xlat7;
float u_xlat8;
bvec2 u_xlatb8;
vec3 u_xlat9;
mediump vec3 u_xlat16_9;
vec3 u_xlat10;
mediump vec2 u_xlat16_11;
float u_xlat12;
bool u_xlatb12;
vec2 u_xlat13;
bool u_xlatb13;
bool u_xlatb14;
float u_xlat16;
uint u_xlatu16;
bvec2 u_xlatb16;
vec2 u_xlat18;
uint u_xlatu18;
bool u_xlatb18;
vec2 u_xlat20;
vec2 u_xlat21;
bool u_xlatb21;
float u_xlat24;
bool u_xlatb24;
float u_xlat26;
float u_xlat28;
bool u_xlatb28;
float u_xlat29;
bool u_xlatb29;
void main()
{
    u_xlatb0.x = vs_TEXCOORD1.w>=2.0;
    u_xlat8 = vs_TEXCOORD1.w + -2.0;
    u_xlat16_1 = (u_xlatb0.x) ? u_xlat8 : vs_TEXCOORD1.w;
    u_xlatb8.x = vs_TEXCOORD1.x==1.0;
    if(u_xlatb8.x){
        u_xlatb8.x = vec4(0.0, 0.0, 0.0, 0.0)!=vec4(u_xlat16_1);
        if(u_xlatb8.x){
            u_xlatb8.xy = lessThan(vec4(-9999.0, -9999.0, 0.0, 0.0), vs_TEXCOORD4.xzxx).xy;
            if(u_xlatb8.x){
                u_xlat8 = dot(vs_TEXCOORD4.xy, vs_TEXCOORD4.xy);
                u_xlat8 = sqrt(u_xlat8);
                u_xlat8 = u_xlat8 + -1.0;
                u_xlat2.x = dFdx(u_xlat8);
                u_xlat2.y = dFdy(u_xlat8);
                u_xlat24 = dot(u_xlat2.xy, u_xlat2.xy);
                u_xlat24 = sqrt(u_xlat24);
                u_xlat8 = u_xlat8 / u_xlat24;
                u_xlat8 = (-u_xlat8) + 0.5;
                u_xlat8 = clamp(u_xlat8, 0.0, 1.0);
            } else {
                u_xlat8 = 1.0;
            }
            if(u_xlatb8.y){
                u_xlat16 = dot(vs_TEXCOORD4.zw, vs_TEXCOORD4.zw);
                u_xlat16 = sqrt(u_xlat16);
                u_xlat16 = u_xlat16 + -1.0;
                u_xlat2.x = dFdx(u_xlat16);
                u_xlat2.y = dFdy(u_xlat16);
                u_xlat24 = dot(u_xlat2.xy, u_xlat2.xy);
                u_xlat24 = sqrt(u_xlat24);
                u_xlat16 = u_xlat16 / u_xlat24;
                u_xlat16 = (-u_xlat16) + 0.5;
                u_xlat16 = clamp(u_xlat16, 0.0, 1.0);
                u_xlat16 = (-u_xlat16) + 1.0;
                u_xlat8 = u_xlat16 * u_xlat8;
            }
        } else {
            u_xlat8 = 1.0;
        }
        u_xlat16_9.xyz = vs_COLOR0.xyz;
        u_xlat16_3 = vs_COLOR0.w;
    } else {
        u_xlatb16.x = vs_TEXCOORD1.x==3.0;
        if(u_xlatb16.x){
            u_xlatb16.x = vs_TEXCOORD1.y<4.0;
            if(u_xlatb16.x){
                u_xlatb16.x = vs_TEXCOORD1.y<2.0;
                if(u_xlatb16.x){
                    u_xlatb16.x = vs_TEXCOORD1.y<1.0;
                    if(u_xlatb16.x){
                        u_xlat16_2 = texture(_Texture0, vs_TEXCOORD0.xy);
                    } else {
                        u_xlat16_2 = texture(_Texture1, vs_TEXCOORD0.xy);
                    }
                } else {
                    u_xlatb16.x = vs_TEXCOORD1.y<3.0;
                    if(u_xlatb16.x){
                        u_xlat16_2 = texture(_Texture2, vs_TEXCOORD0.xy);
                    } else {
                        u_xlat16_2 = texture(_Texture3, vs_TEXCOORD0.xy);
                    }
                }
            } else {
                u_xlatb16.x = vs_TEXCOORD1.y<6.0;
                if(u_xlatb16.x){
                    u_xlatb16.x = vs_TEXCOORD1.y<5.0;
                    if(u_xlatb16.x){
                        u_xlat16_2 = texture(_Texture4, vs_TEXCOORD0.xy);
                    } else {
                        u_xlat16_2 = texture(_Texture5, vs_TEXCOORD0.xy);
                    }
                } else {
                    u_xlatb16.x = vs_TEXCOORD1.y<7.0;
                    if(u_xlatb16.x){
                        u_xlat16_2 = texture(_Texture6, vs_TEXCOORD0.xy);
                    } else {
                        u_xlat16_2 = texture(_Texture7, vs_TEXCOORD0.xy);
                    }
                }
            }
            u_xlat2 = u_xlat16_2 * vs_COLOR0;
            u_xlatb16.x = vec4(0.0, 0.0, 0.0, 0.0)!=vec4(u_xlat16_1);
            if(u_xlatb16.x){
                u_xlatb16.xy = lessThan(vec4(-9999.0, -9999.0, -9999.0, -9999.0), vs_TEXCOORD4.xzxz).xy;
                if(u_xlatb16.x){
                    u_xlat16 = dot(vs_TEXCOORD4.xy, vs_TEXCOORD4.xy);
                    u_xlat16 = sqrt(u_xlat16);
                    u_xlat16 = u_xlat16 + -1.0;
                    u_xlat4.x = dFdx(u_xlat16);
                    u_xlat4.y = dFdy(u_xlat16);
                    u_xlat4.x = dot(u_xlat4.xy, u_xlat4.xy);
                    u_xlat4.x = sqrt(u_xlat4.x);
                    u_xlat16 = u_xlat16 / u_xlat4.x;
                    u_xlat8 = (-u_xlat16) + 0.5;
                    u_xlat8 = clamp(u_xlat8, 0.0, 1.0);
                } else {
                    u_xlat8 = 1.0;
                }
                if(u_xlatb16.y){
                    u_xlat16 = dot(vs_TEXCOORD4.zw, vs_TEXCOORD4.zw);
                    u_xlat16 = sqrt(u_xlat16);
                    u_xlat16 = u_xlat16 + -1.0;
                    u_xlat4.x = dFdx(u_xlat16);
                    u_xlat4.y = dFdy(u_xlat16);
                    u_xlat24 = dot(u_xlat4.xy, u_xlat4.xy);
                    u_xlat24 = sqrt(u_xlat24);
                    u_xlat16 = u_xlat16 / u_xlat24;
                    u_xlat16 = (-u_xlat16) + 0.5;
                    u_xlat16 = clamp(u_xlat16, 0.0, 1.0);
                    u_xlat16 = (-u_xlat16) + 1.0;
                    u_xlat8 = u_xlat16 * u_xlat8;
                }
            } else {
                u_xlat8 = 1.0;
            }
            u_xlat16_9.xyz = u_xlat2.xyz;
            u_xlat16_3 = u_xlat2.w;
        } else {
            u_xlat16_1 = vs_TEXCOORD1.y + vs_TEXCOORD1.y;
            u_xlatu16 = uint(u_xlat16_1);
            u_xlatb24 = vs_TEXCOORD1.x==2.0;
            if(u_xlatb24){
                u_xlatb24 = vs_TEXCOORD1.y<4.0;
                if(u_xlatb24){
                    u_xlatb2 = vs_TEXCOORD1.y<2.0;
                    if(u_xlatb2){
                        u_xlatb2 = vs_TEXCOORD1.y<1.0;
                        if(u_xlatb2){
                            u_xlat16_2.x = texture(_Texture0, vs_TEXCOORD0.xy).w;
                        } else {
                            u_xlat16_2.x = texture(_Texture1, vs_TEXCOORD0.xy).w;
                        }
                    } else {
                        u_xlatb18 = vs_TEXCOORD1.y<3.0;
                        if(u_xlatb18){
                            u_xlat16_2.x = texture(_Texture2, vs_TEXCOORD0.xy).w;
                        } else {
                            u_xlat16_2.x = texture(_Texture3, vs_TEXCOORD0.xy).w;
                        }
                    }
                } else {
                    u_xlatb18 = vs_TEXCOORD1.y<6.0;
                    if(u_xlatb18){
                        u_xlatb18 = vs_TEXCOORD1.y<5.0;
                        if(u_xlatb18){
                            u_xlat16_2.x = texture(_Texture4, vs_TEXCOORD0.xy).w;
                        } else {
                            u_xlat16_2.x = texture(_Texture5, vs_TEXCOORD0.xy).w;
                        }
                    } else {
                        u_xlatb18 = vs_TEXCOORD1.y<7.0;
                        if(u_xlatb18){
                            u_xlat16_2.x = texture(_Texture6, vs_TEXCOORD0.xy).w;
                        } else {
                            u_xlat16_2.x = texture(_Texture7, vs_TEXCOORD0.xy).w;
                        }
                    }
                }
                u_xlatb18 = 0.0<_TextureInfo[int(u_xlatu16)].w;
                if(u_xlatb18){
                    u_xlat4 = vs_TEXCOORD3.xyxy + vec4(0.5, 3.5, 0.5, 1.5);
                    u_xlat4 = u_xlat4 * _ShaderInfoTex_TexelSize.xyxy;
                    u_xlat5 = textureLod(_ShaderInfoTex, u_xlat4.xy, 0.0);
                    u_xlat18.x = -1.5 + _TextureInfo[int(u_xlatu16)].w;
                    u_xlat5 = u_xlat18.xxxx * u_xlat5;
                    u_xlat6.y = u_xlat5.w * 0.25;
                    u_xlat16_1 = vs_TEXCOORD1.y * 2.0 + 1.0;
                    u_xlatu18 = uint(u_xlat16_1);
                    u_xlat4.xy = u_xlat5.xy * _TextureInfo[int(u_xlatu16)].yy + vs_TEXCOORD0.xy;
                    if(u_xlatb24){
                        u_xlatb24 = vs_TEXCOORD1.y<2.0;
                        if(u_xlatb24){
                            u_xlatb24 = vs_TEXCOORD1.y<1.0;
                            if(u_xlatb24){
                                u_xlat16_2.y = texture(_Texture0, u_xlat4.xy).w;
                            } else {
                                u_xlat16_2.y = texture(_Texture1, u_xlat4.xy).w;
                            }
                        } else {
                            u_xlatb24 = vs_TEXCOORD1.y<3.0;
                            if(u_xlatb24){
                                u_xlat16_2.y = texture(_Texture2, u_xlat4.xy).w;
                            } else {
                                u_xlat16_2.y = texture(_Texture3, u_xlat4.xy).w;
                            }
                        }
                    } else {
                        u_xlatb24 = vs_TEXCOORD1.y<6.0;
                        if(u_xlatb24){
                            u_xlatb24 = vs_TEXCOORD1.y<5.0;
                            if(u_xlatb24){
                                u_xlat16_2.y = texture(_Texture4, u_xlat4.xy).w;
                            } else {
                                u_xlat16_2.y = texture(_Texture5, u_xlat4.xy).w;
                            }
                        } else {
                            u_xlatb24 = vs_TEXCOORD1.y<7.0;
                            if(u_xlatb24){
                                u_xlat16_2.y = texture(_Texture6, u_xlat4.xy).w;
                            } else {
                                u_xlat16_2.y = texture(_Texture7, u_xlat4.xy).w;
                            }
                        }
                    }
                    u_xlat6.x = (-u_xlat6.y);
                    u_xlat6.z = 0.0;
                    u_xlat6.xyz = u_xlat6.xyz + vs_TEXCOORD4.xxx;
                    u_xlat24 = dFdx(vs_TEXCOORD0.y);
                    u_xlat26 = dFdy(vs_TEXCOORD0.y);
                    u_xlat24 = abs(u_xlat24) + abs(u_xlat26);
                    u_xlat7.xyz = u_xlat16_2.xxy + vec3(-0.5, -0.5, -0.5);
                    u_xlat6.xyz = u_xlat7.xyz * _TextureInfo[int(u_xlatu16)].www + u_xlat6.xyz;
                    u_xlat6.xyz = u_xlat6.xyz + u_xlat6.xyz;
                    u_xlat5.x = float(0.0);
                    u_xlat5.y = float(0.0);
                    u_xlat10.xyz = _TextureInfo[int(u_xlatu18)].yyy * vec3(u_xlat24) + u_xlat5.xyz;
                    u_xlat10.xyz = u_xlat6.xyz / u_xlat10.xyz;
                    u_xlat10.xyz = u_xlat10.xyz + vec3(0.5, 0.5, 0.5);
                    u_xlat10.xyz = clamp(u_xlat10.xyz, 0.0, 1.0);
                    if(u_xlatb0.x){
                        u_xlat0.xw = vs_TEXCOORD3.xy + vec2(0.5, 0.5);
                        u_xlat0.xw = u_xlat0.xw * _ShaderInfoTex_TexelSize.xy;
                        u_xlat5 = textureLod(_ShaderInfoTex, u_xlat0.xw, 0.0);
                        u_xlat6.w = u_xlat5.w * vs_TEXCOORD1.z;
                    } else {
                        u_xlat5.xyz = vs_COLOR0.xyz;
                        u_xlat6.w = vs_COLOR0.w;
                    }
                    u_xlat6.xyz = u_xlat5.xyz * u_xlat6.www;
                    u_xlat4 = textureLod(_ShaderInfoTex, u_xlat4.zw, 0.0);
                    u_xlat5.w = u_xlat4.w * vs_TEXCOORD1.z;
                    u_xlat5.xyz = u_xlat4.xyz * u_xlat5.www;
                    u_xlat0.xw = (-u_xlat10.xy) + vec2(1.0, 1.0);
                    u_xlat4 = u_xlat0.xxxx * u_xlat5;
                    u_xlat4 = u_xlat10.yyyy * u_xlat4;
                    u_xlat4 = u_xlat6 * u_xlat10.xxxx + u_xlat4;
                    u_xlat10.xy = vs_TEXCOORD3.xy + vec2(0.5, 2.5);
                    u_xlat10.xy = u_xlat10.xy * _ShaderInfoTex_TexelSize.xy;
                    u_xlat5 = textureLod(_ShaderInfoTex, u_xlat10.xy, 0.0);
                    u_xlat10.x = u_xlat5.w * vs_TEXCOORD1.z;
                    u_xlat6.w = u_xlat10.z * u_xlat10.x;
                    u_xlat6.xyz = u_xlat5.xyz * u_xlat6.www;
                    u_xlat5 = u_xlat0.xxxx * u_xlat6;
                    u_xlat4 = u_xlat5 * u_xlat0.wwww + u_xlat4;
                    u_xlatb0.x = 0.0<u_xlat4.w;
                    u_xlat0.x = (u_xlatb0.x) ? u_xlat4.w : 1.0;
                    u_xlat9.xyz = u_xlat4.xyz / u_xlat0.xxx;
                    u_xlat16_9.xyz = u_xlat9.xyz;
                    u_xlat16_3 = u_xlat4.w;
                } else {
                    u_xlat3 = u_xlat16_2.x * vs_COLOR0.w;
                    u_xlat16_9.xyz = vs_COLOR0.xyz;
                    u_xlat16_3 = u_xlat3;
                }
            } else {
                u_xlat2.y = vs_TEXCOORD1.z + 0.5;
                u_xlat2.x = float(0.5);
                u_xlat18.y = float(0.0);
                u_xlat0.xw = u_xlat2.xy * _GradientSettingsTex_TexelSize.xy;
                u_xlat16_4 = textureLod(_GradientSettingsTex, u_xlat0.xw, 0.0);
                u_xlatb4.x = 0.0<u_xlat16_4.x;
                u_xlat20.xy = u_xlat16_4.zw + vec2(-0.5, -0.5);
                u_xlat20.xy = u_xlat20.xy + u_xlat20.xy;
                u_xlat5.xy = vs_TEXCOORD0.xy + vec2(-0.5, -0.5);
                u_xlat5.xy = u_xlat5.xy * vec2(2.0, 2.0) + (-u_xlat20.xy);
                u_xlat21.x = dot(u_xlat5.xy, u_xlat5.xy);
                u_xlat21.x = inversesqrt(u_xlat21.x);
                u_xlat21.xy = u_xlat21.xx * u_xlat5.xy;
                u_xlat6.x = dot((-u_xlat20.xy), u_xlat21.xy);
                u_xlat20.x = dot(u_xlat20.xy, u_xlat20.xy);
                u_xlat20.x = (-u_xlat6.x) * u_xlat6.x + u_xlat20.x;
                u_xlat20.x = (-u_xlat20.x) + 1.0;
                u_xlat20.x = sqrt(u_xlat20.x);
                u_xlat28 = (-u_xlat20.x) + u_xlat6.x;
                u_xlat20.x = u_xlat20.x + u_xlat6.x;
                u_xlat6.x = min(u_xlat20.x, u_xlat28);
                u_xlatb14 = u_xlat6.x<0.0;
                u_xlat20.x = max(u_xlat20.x, u_xlat28);
                u_xlat20.x = (u_xlatb14) ? u_xlat20.x : u_xlat6.x;
                u_xlat20.xy = u_xlat20.xx * u_xlat21.xy;
                u_xlatb21 = 9.99999975e-05>=abs(u_xlat20.x);
                u_xlatb29 = 9.99999975e-05<abs(u_xlat20.y);
                u_xlat20.xy = u_xlat5.xy / u_xlat20.xy;
                u_xlat28 = u_xlatb29 ? u_xlat20.y : float(0.0);
                u_xlat13.x = (u_xlatb21) ? u_xlat28 : u_xlat20.x;
                u_xlat13.y = 0.0;
                u_xlat5.yz = (u_xlatb4.x) ? u_xlat13.xy : vs_TEXCOORD0.xy;
                u_xlat16_1 = u_xlat16_4.y * 255.0;
                u_xlat16_1 = roundEven(u_xlat16_1);
                u_xlati4 = int(u_xlat16_1);
                u_xlatb12 = u_xlat5.y>=(-u_xlat5.y);
                u_xlat20.x = fract(abs(u_xlat5.y));
                u_xlat12 = (u_xlatb12) ? u_xlat20.x : (-u_xlat20.x);
                u_xlat12 = (u_xlati4 != 0) ? u_xlat5.y : u_xlat12;
                u_xlatb4.xz = equal(ivec4(u_xlati4), ivec4(1, 0, 2, 0)).xz;
                u_xlat28 = u_xlat12;
                u_xlat28 = clamp(u_xlat28, 0.0, 1.0);
                u_xlat4.x = (u_xlatb4.x) ? u_xlat28 : u_xlat12;
                u_xlat12 = u_xlat4.x * 0.5;
                u_xlatb28 = u_xlat12>=(-u_xlat12);
                u_xlat12 = fract(abs(u_xlat12));
                u_xlat12 = (u_xlatb28) ? u_xlat12 : (-u_xlat12);
                u_xlat28 = u_xlat12 + u_xlat12;
                u_xlatb12 = 0.5<u_xlat12;
                u_xlatb13 = u_xlat28>=(-u_xlat28);
                u_xlat29 = fract(abs(u_xlat28));
                u_xlat13.x = (u_xlatb13) ? u_xlat29 : (-u_xlat29);
                u_xlat13.x = (-u_xlat13.x) + 1.0;
                u_xlat12 = (u_xlatb12) ? u_xlat13.x : u_xlat28;
                u_xlat5.x = (u_xlatb4.z) ? u_xlat12 : u_xlat4.x;
                u_xlat18.x = _GradientSettingsTex_TexelSize.x;
                u_xlat2.xy = u_xlat2.xy * _GradientSettingsTex_TexelSize.xy + u_xlat18.xy;
                u_xlat16_4 = textureLod(_GradientSettingsTex, u_xlat2.xy, 0.0);
                u_xlat2.xy = u_xlat16_4.yw * vec2(255.0, 255.0);
                u_xlat16_11.xy = u_xlat16_4.xz * vec2(65025.0, 65025.0) + u_xlat2.xy;
                u_xlat2.xy = u_xlat16_11.xy + vec2(0.5, 0.5);
                u_xlat0.xw = u_xlat18.xy * vec2(2.0, 2.0) + u_xlat0.xw;
                u_xlat16_4 = textureLod(_GradientSettingsTex, u_xlat0.xw, 0.0);
                u_xlat0.xw = u_xlat16_4.yw * vec2(255.0, 255.0);
                u_xlat16_11.xy = u_xlat16_4.xz * vec2(65025.0, 65025.0) + u_xlat0.xw;
                u_xlat0.xw = u_xlat2.xy * _TextureInfo[int(u_xlatu16)].yz;
                u_xlat2.xy = u_xlat16_11.xy * _TextureInfo[int(u_xlatu16)].yz;
                u_xlat0.xz = u_xlat5.xz * u_xlat2.xy + u_xlat0.xw;
                u_xlatb24 = vs_TEXCOORD1.y<4.0;
                if(u_xlatb24){
                    u_xlatb24 = vs_TEXCOORD1.y<2.0;
                    if(u_xlatb24){
                        u_xlatb24 = vs_TEXCOORD1.y<1.0;
                        if(u_xlatb24){
                            u_xlat16_2 = texture(_Texture0, u_xlat0.xz);
                        } else {
                            u_xlat16_2 = texture(_Texture1, u_xlat0.xz);
                        }
                    } else {
                        u_xlatb24 = vs_TEXCOORD1.y<3.0;
                        if(u_xlatb24){
                            u_xlat16_2 = texture(_Texture2, u_xlat0.xz);
                        } else {
                            u_xlat16_2 = texture(_Texture3, u_xlat0.xz);
                        }
                    }
                } else {
                    u_xlatb24 = vs_TEXCOORD1.y<6.0;
                    if(u_xlatb24){
                        u_xlatb24 = vs_TEXCOORD1.y<5.0;
                        if(u_xlatb24){
                            u_xlat16_2 = texture(_Texture4, u_xlat0.xz);
                        } else {
                            u_xlat16_2 = texture(_Texture5, u_xlat0.xz);
                        }
                    } else {
                        u_xlatb24 = vs_TEXCOORD1.y<7.0;
                        if(u_xlatb24){
                            u_xlat16_2 = texture(_Texture6, u_xlat0.xz);
                        } else {
                            u_xlat16_2 = texture(_Texture7, u_xlat0.xz);
                        }
                    }
                }
                u_xlat2 = u_xlat16_2 * vs_COLOR0;
                u_xlat16_9.xyz = u_xlat2.xyz;
                u_xlat16_3 = u_xlat2.w;
            }
            u_xlat8 = 1.0;
        }
    }
    u_xlatb0.xz = lessThan(abs(vs_TEXCOORD0.zzwz), vec4(1.00010002, 0.0, 1.00010002, 0.0)).xz;
    u_xlatb0.x = u_xlatb0.x && u_xlatb0.z;
    u_xlat0.x = u_xlatb0.x ? 1.0 : float(0.0);
    u_xlat16 = u_xlat0.x * u_xlat8;
    u_xlat0.x = u_xlat8 * u_xlat0.x + -0.00300000003;
    u_xlatb0.x = u_xlat0.x<0.0;
    if(u_xlatb0.x){discard;}
    u_xlat0.x = u_xlat16 * u_xlat16_3;
    SV_Target0.xyz = u_xlat16_9.xyz;
    SV_Target0.w = u_xlat0.x;
    return;
}

#endif
