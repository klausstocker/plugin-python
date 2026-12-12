// Exercise the shared REST client with Node's runner and a stubbed fetch.
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const path = require('node:path');
const {test} = require('node:test');
const vm = require('node:vm');

const source = readFileSync(path.join(__dirname, '..', 'core', 'resources', 'plugins', 'plugintools.js'), 'utf8');

function createClient(fetch, options) {
    const context = vm.createContext({fetch});
    vm.runInContext(source, context);
    return context.LeTToPluginClient.createRestClient('/pluginsql', options);
}

function jsonResponse(data, status = 200) {
    return new Response(JSON.stringify(data), {status, headers: {'Content-Type': 'application/json'}});
}

test('parallel student requests share one token lookup and reuse its token', async () => {
    const calls = [];
    let provideToken;
    const tokenResponse = new Promise(resolve => { provideToken = resolve; });
    const client = createClient((url, options) => {
        calls.push({url, options});
        return url.endsWith('/exectoken') ? tokenResponse : jsonResponse({output: 'ok'});
    });

    const run = client.postJson('/run', {code: 'SELECT 1'});
    const format = client.postJson('/format', {code: 'SELECT 2'});
    assert.equal(calls.length, 1);
    assert.equal(calls[0].url, '/pluginsql/exectoken');
    assert.equal(calls[0].options.method, 'GET');
    assert.equal(calls[0].options.credentials, 'include');
    assert.equal(calls[0].options.body, undefined);
    provideToken(jsonResponse({token: 'student-token'}));

    assert.equal((await run).output, 'ok');
    assert.equal((await format).output, 'ok');
    await client.postJson('/test', {code: 'SELECT 3'});
    assert.deepEqual(calls.slice(1).map(call => call.url), ['/pluginsql/run', '/pluginsql/format', '/pluginsql/test']);
    for (const [index, {options}] of calls.slice(1).entries()) {
        assert.equal(options.method, 'POST');
        assert.equal(options.credentials, 'include');
        assert.equal(options.headers.Authorization, 'Bearer student-token');
        assert.equal(options.headers['Content-Type'], 'application/json');
        assert.deepEqual(JSON.parse(options.body), {code: 'SELECT ' + (index + 1)});
    }
});

test('a teacher sends the secret in the token body and receives HTTP diagnostics', async () => {
    const calls = [];
    const client = createClient((url, options) => {
        calls.push({url, options});
        return url.endsWith('/exectoken')
            ? jsonResponse({token: 'teacher-token'})
            : jsonResponse({detail: [{msg: 'invalid example index'}]}, 422);
    }, {teacherSecret: 'teacher-secret'});

    await assert.rejects(client.postJson('/example', {index: 4}), /HTTP 422.*invalid example index/);
    assert.equal(calls.length, 2);
    assert.equal(calls[0].url, '/pluginsql/exectoken');
    assert.equal(calls[0].options.method, 'POST');
    assert.equal(calls[0].options.credentials, 'include');
    assert.deepEqual(JSON.parse(calls[0].options.body), {secret: 'teacher-secret'});
    assert.equal(calls[1].url, '/pluginsql/example');
    assert.equal(calls[1].options.headers.Authorization, 'Bearer teacher-token');
    assert.deepEqual(JSON.parse(calls[1].options.body), {index: 4});
    assert.equal((await client.authorization()).Authorization, 'Bearer teacher-token');
    assert.equal(calls.length, 2);
});

test('a failed token lookup can be retried on the next action', async () => {
    let lookups = 0;
    const client = createClient((url, {headers}) => {
        if (url.endsWith('/exectoken')) {
            return ++lookups === 1 ? jsonResponse({}, 503) : jsonResponse({token: 'recovered'});
        }
        return headers.Authorization === 'Bearer recovered'
            ? jsonResponse({output: 'ok'})
            : jsonResponse({output: 'Sitzung abgelaufen.'}, 401);
    });

    await assert.rejects(client.postJson('/run', {}), {message: 'Sitzung abgelaufen.'});
    assert.equal((await client.postJson('/run', {})).output, 'ok');
    assert.equal(lookups, 2);
});

test('a configuration dialog with an empty secret requests a student token', async () => {
    const client = createClient((url, options) => {
        assert.equal(url, '/pluginsql/exectoken');
        assert.equal(options.method, 'GET');
        assert.equal(options.body, undefined);
        return jsonResponse({token: 'student-token'});
    }, {teacherSecret: ''});
    assert.equal((await client.authorization()).Authorization, 'Bearer student-token');
});

test('student errors without public output use a generic message', async () => {
    const client = createClient(url => url.endsWith('/exectoken')
        ? jsonResponse({token: 'student-token'})
        : jsonResponse({detail: 'private error context'}, 422));
    await assert.rejects(client.postJson('/run', {}), {
        message: 'Die Ausführung ist derzeit nicht möglich. Bitte später erneut versuchen.'
    });
});

test('read-only clients perform no token or execution requests', async () => {
    let requests = 0;
    const client = createClient(() => { requests++; }, {active: false});
    assert.equal(Object.keys(await client.authorization()).length, 0);
    await assert.rejects(client.postJson('/run', {}), /derzeit nicht möglich/);
    assert.equal(requests, 0);
});
