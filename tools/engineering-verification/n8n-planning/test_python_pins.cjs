'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { inspectPythonPins } = require('./python_pins.cjs');
const sha='a'.repeat(40);
const doc=(text,path='requirements.txt')=>({text,path,sha});
test('comments, whitespace and simple exact versions',()=>{
 const p=inspectPythonPins([doc('# intro\nfoo==1.2a1\nbar[abc] == 2.0 # pinned\n')],[]);
 assert.equal(p.status,'STATIC_PASS');
 assert.deepEqual(p.files[0].counts,{pinned:2,unpinned:0,review:0});
});
test('bare, ranged, wildcard declarations are independent source findings',()=>{
 const p=inspectPythonPins([doc('a\nb>=1.0,<2\nc==1.*')],[]);
 assert.equal(p.status,'STATIC_FINDINGS');
 assert.deepEqual(p.files[0].observations.map(x=>x.line),[1,2,3]);
 assert.equal(p.files[0].blob_sha,sha);
});
test('includes, invocations, markers and direct references are never followed or reflected',()=>{
 const p=inspectPythonPins([doc('-r ../secret.txt\na @ https://example.invalid/SECRET\nb==1.0 ; sys_platform=="win32"\n')],[]);
 assert.equal(p.status,'PARTIAL');
 assert.equal(p.files[0].counts.review,3);
 assert.doesNotMatch(JSON.stringify(p),/SECRET|secret\.txt|sys_platform/);
});
test('confirmed ranges survive unsupported lines and omitted documents',()=>{
 const p=inspectPythonPins([doc('foo>=1\n-r other.txt')],['tools/requirements-dev.txt']);
 assert.equal(p.status,'PARTIAL');
 assert.equal(p.files[0].counts.unpinned,1);
 assert.equal(p.omitted.length,1);
});
test('missing or empty input does not pass',()=>{
 assert.equal(inspectPythonPins([],[]).status,'NOT_TESTED');
 assert.equal(inspectPythonPins([doc('# comment only')],[]).status,'PARTIAL');
 assert.equal(inspectPythonPins([doc(null)],[]).status,'PARTIAL');
});
test('no coverage or claim of vulnerability and no runtime',()=>{
 const p=inspectPythonPins([doc('alpha==1')],[]);
 assert.equal(p.dependency_resolution,'NOT_TESTED');
 assert.equal(p.vulnerability_scan,'NOT_TESTED');
 assert.equal(p.target_code_executed,false);
});

const { build } = require('./build_python_pins.cjs');
const nodes=Object.fromEntries(build().map(x=>[x.nodeName,x.parameters.jsCode]));
const execute=(name,input,upstream)=>new Function('$input','$',nodes[name])(
 {first:()=>({json:input}),all:()=>input.map(json=>({json}))},
 key=>({first:()=>({json:upstream[key]})}))[0].json;
test('exact acquisition graph keeps npm, excludes vendor and omits oversized Python',()=>{
 const entry=(path,sha,size)=>({path,sha,size,mode:'100644',type:'blob'});
 const target={repository:'org/repo',commit:'d'.repeat(40),tree:'e'.repeat(40)};
 const output=execute('Plan source acquisition',
  {statusCode:200,body:{sha:target.tree,truncated:false,tree:[
    entry('package.json',sha,2),entry('requirements.txt','b'.repeat(40),5),
    entry('vendor/requirements.txt','c'.repeat(40),5),
    entry('requirements-large.txt','f'.repeat(40),65537),
  ]}}, {'Admit repository':{target}});
 assert.deepEqual(output.manifests.map(x=>x.path),['package.json','requirements.txt']);
 assert.deepEqual(output.pythonOmitted,['requirements-large.txt']);
 assert.match(output.requests[1].url,/^https:\/\/api\.github\.com\/repos\/org\/repo\/git\/blobs\/b{40}$/);
 const observations=output.requests.map(e=>({sha:e.sha,observed_sha:e.sha,body:e.path.endsWith('.txt')?'a>=1':'{}'}));
 const result=execute('Verify source and extract metadata',observations,{'Plan source acquisition':output});
 assert.equal(result.docs[1].text,'a>=1');
 assert.equal(result.docs[1].sha,'b'.repeat(40));
 observations[1].observed_sha=sha;
 assert.throws(()=>execute('Verify source and extract metadata',observations,
                           {'Plan source acquisition':output}),/GIT_OBJECT_HASH_MISMATCH/);
});
