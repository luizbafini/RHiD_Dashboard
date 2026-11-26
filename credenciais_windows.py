"""Proteção DPAPI de credenciais vinculada à conta Windows."""
import ctypes
from ctypes import wintypes

class Blob(ctypes.Structure):
    _fields_=[('size',wintypes.DWORD),('data',ctypes.POINTER(ctypes.c_ubyte))]

def _transform(data,decrypt=False):
    buf=ctypes.create_string_buffer(data);source=Blob(len(data),ctypes.cast(buf,ctypes.POINTER(ctypes.c_ubyte)));target=Blob()
    lib=ctypes.WinDLL('Crypt32',use_last_error=True)
    fn=lib.CryptUnprotectData if decrypt else lib.CryptProtectData
    fn.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)]
    fn.restype=wintypes.BOOL
    if not fn(ctypes.byref(source),None,None,None,None,1,ctypes.byref(target)):
        raise RuntimeError('Não foi possível acessar a credencial protegida. Utilize a mesma conta Windows que configurou o banco.')
    free=ctypes.WinDLL('Kernel32').LocalFree;free.argtypes=[ctypes.c_void_p];free.restype=ctypes.c_void_p
    try:return ctypes.string_at(target.data,target.size)
    finally:free(ctypes.cast(target.data,ctypes.c_void_p))

def proteger(text):return _transform(text.encode('utf-8'))
def recuperar(data):return _transform(data,True).decode('utf-8')
