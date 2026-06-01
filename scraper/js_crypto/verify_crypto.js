// 加载教务系统的加密 JS 文件，生成参考测试向量
global.window = global;
global.document = {};

require('./md5.js');
require('./base64.js');
require('./utf.js');
require('./jkingo.des.js');

// 1. MD5
console.log("JS_MD5('abc') = " + hex_md5("abc"));

// 2. Base64
console.log("JS_B64('abc') = " + base64encode("abc"));

// 3. DES
var key = "test1234";
var data = "hello";
var enc = strEnc(data, key, null, null);
console.log("JS_strEnc('hello', 'test1234') = " + enc);

// 4. 密码加密
console.log("JS_pwd = " + hex_md5(hex_md5("123456") + hex_md5("abcd")));

// 5. 参数加密
var params = "_uabcd=test&_pabcd=pass&randnumber=abcd";
var dkey = "testkey1";
var ts = "1234567890";
var token = hex_md5(hex_md5(params) + hex_md5(ts));
var enc_params = strEnc(params, dkey, null, null);
var b64_params = base64encode(enc_params);
console.log("JS_token = " + token);
console.log("JS_enc_params_b64 = " + b64_params);
