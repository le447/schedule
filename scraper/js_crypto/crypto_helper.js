// 青果教务系统加密助手 - 供 Python 调用
// 用法: node crypto_helper.js <operation> <args...>
//
// 操作:
//   strEnc <data> <key> [key2] [key3]  - DES 加密，输出 hex
//   strDec <data> <key> [key2] [key3]  - DES 解密
//   encParams <paramsStr> <tempDeskey> <timestamp>  - getEncParams
//   encryptPwd <rawPassword> <randnumber>  - 密码加密
//   encodeUser <username> <sessionid>  - 用户名编码

var fs = require('fs');
var vm = require('vm');

// 加载所有 JS 加密库到全局作用域
function loadScript(path) {
    var code = fs.readFileSync(path, 'utf8');
    var script = new vm.Script(code);
    script.runInContext(ctx);
}

var ctx = vm.createContext({});
global.__proto__ = ctx; // 让已加载的函数在 global 也可访问

// 直接 eval 到 global
var md5_code = fs.readFileSync(__dirname + '/md5.js', 'utf8');
var base64_code = fs.readFileSync(__dirname + '/base64.js', 'utf8');
var utf_code = fs.readFileSync(__dirname + '/utf.js', 'utf8');
var des_code = fs.readFileSync(__dirname + '/jkingo.des.js', 'utf8');

// 在 Node.js 中，需要通过 vm 执行才能访问到定义的函数
var sandbox = {};
vm.createContext(sandbox);
var all_code = md5_code + '\n' + base64_code + '\n' + utf_code + '\n' + des_code + '\n';
all_code += 'hex_md5; base64encode; base64decode; utf16to8; utf8to16; strEnc; strDec;\n';
var script = new vm.Script(all_code);
script.runInContext(sandbox);

// 现在 sandbox 中有所有函数
var hex_md5 = sandbox.hex_md5;
var base64encode = sandbox.base64encode;
var base64decode = sandbox.base64decode;
var utf16to8 = sandbox.utf16to8;
var utf8to16 = sandbox.utf8to16;
var strEnc = sandbox.strEnc;
var strDec = sandbox.strDec;

var operation = process.argv[2];

switch (operation) {
    case 'strEnc':
        var data = process.argv[3];
        var key1 = process.argv[4] || null;
        var key2 = process.argv[5] || null;
        var key3 = process.argv[6] || null;
        console.log(strEnc(data, key1, key2, key3));
        break;

    case 'strDec':
        var data = process.argv[3];
        var key1 = process.argv[4] || null;
        var key2 = process.argv[5] || null;
        var key3 = process.argv[6] || null;
        console.log(strDec(data, key1, key2, key3));
        break;

    case 'encParams':
        var paramsStr = process.argv[3];
        var tempDeskey = process.argv[4];
        var timestamp = process.argv[5];
        var token = hex_md5(hex_md5(paramsStr) + hex_md5(timestamp));
        var enc = strEnc(paramsStr, tempDeskey, null, null);
        var b64 = base64encode(enc);
        console.log('params=' + b64 + '&token=' + token + '&timestamp=' + timestamp);
        break;

    case 'encryptPwd':
        var rawPwd = process.argv[3];
        var randnumber = process.argv[4];
        console.log(hex_md5(hex_md5(rawPwd) + hex_md5(randnumber.toLowerCase())));
        break;

    case 'encodeUser':
        var username = process.argv[3];
        var sessionid = process.argv[4];
        console.log(base64encode(username + ';;' + sessionid));
        break;

    case 'md5':
        console.log(hex_md5(process.argv[3]));
        break;

    case 'b64encode':
        console.log(base64encode(process.argv[3]));
        break;

    default:
        console.error('Unknown operation: ' + operation);
        process.exit(1);
}
