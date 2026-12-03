import ctypes as c,os
from PIL import Image
os.environ['EGL_PLATFORM']='surfaceless'; os.environ['LIBGL_ALWAYS_SOFTWARE']='1'
E=c.CDLL('libEGL.so.1'); G=c.CDLL('libGL.so.1'); P=c.c_void_p; I=c.c_int; U=c.c_uint
def fn(lib,name,rest,args):
 f=getattr(lib,name);f.restype=rest;f.argtypes=args;return f
D=fn(E,'eglGetDisplay',P,[P])(None); a=I();b=I(); assert fn(E,'eglInitialize',U,[P,c.POINTER(I),c.POINTER(I)])(D,c.byref(a),c.byref(b));assert fn(E,'eglBindAPI',U,[U])(0x30A2)
attr=(I*7)(0x3033,1,0x3040,8,0x3024,8,0x3038); cfg=P(); num=I();assert fn(E,'eglChooseConfig',U,[P,c.POINTER(I),c.POINTER(P),I,c.POINTER(I)])(D,attr,c.byref(cfg),1,c.byref(num)) and num.value
ctx=fn(E,'eglCreateContext',P,[P,P,P,c.POINTER(I)])(D,cfg,None,(I*1)(0x3038)); assert ctx; assert fn(E,'eglMakeCurrent',U,[P,P,P,P])(D,None,None,ctx)
def decode(raw,w,h,fmt):
 tex=U();fn(G,'glGenTextures',None,[I,c.POINTER(U)])(1,c.byref(tex));fn(G,'glBindTexture',None,[U,U])(0xDE1,tex); fn(G,'glCompressedTexImage2D',None,[U,I,U,I,I,I,I,P])(0xDE1,0,{47:0x9278,45:0x9274,48:0x93B0,49:0x93B2,50:0x93B4,51:0x93B7,52:0x93BB,53:0x93BD}[fmt],w,h,0,len(raw),c.c_char_p(raw)); assert fn(G,'glGetError',U,[])()==0
 out=c.create_string_buffer(w*h*4);fn(G,'glGetTexImage',None,[U,I,U,U,P])(0xDE1,0,0x1908,0x1401,out);assert fn(G,'glGetError',U,[])()==0;fn(G,'glDeleteTextures',None,[I,c.POINTER(U)])(1,c.byref(tex));return Image.frombytes('RGBA',(w,h),out.raw).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
