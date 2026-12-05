'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {inspectSeedSource}=require('./seed_source.cjs');
const root='supabase/config.toml', sha='a'.repeat(40);
const d=(text,path=root)=>({text,path,sha});
const run=(text,paths=[],omitted=[])=>inspectSeedSource([d(text)],paths,omitted);
const exact='[db.seed]\nenabled = true\nsql_paths = ["./seed.sql"]';
test('enabled explicit seed is checked only against the exact Git file list',()=>{
 const r=run(exact,['supabase/seed.sql']);
 assert.equal(r.status,'STATIC_PASS');
 assert.equal(r.database_execution,'NOT_TESTED');
 const missing=run(exact,['Seed.sql','other/supabase/seed.sql']);
 assert.equal(missing.status,'STATIC_FINDINGS');
 assert.deepEqual(missing.configs[0].missing,[{path:'supabase/seed.sql',line:3}]);
 assert.equal(missing.configs[0].blob_sha,sha);
});
test('nested config anchors relative paths in its own Supabase directory',()=>{
 assert.equal(inspectSeedSource([d(exact,'apps/api/supabase/config.toml')],
 ['apps/api/supabase/seed.sql'],[]).status,'STATIC_PASS');
});
test('defaults, disabled seed and absent config are not treated as checked',()=>{
 assert.equal(run(exact.replace('true','false')).status,'NOT_TESTED');
 assert.equal(run(exact.replace('enabled = true','')).status,'PARTIAL');
 assert.equal(inspectSeedSource([],['supabase/seed.sql'],[]).status,'NOT_TESTED');
 assert.equal(inspectSeedSource([],[],[root]).status,'PARTIAL');
});
test('glob, traversal and multiline strings are not resolved by this check',()=>{
 for(const text of [exact.replace('./seed.sql','./*.sql'),exact.replace('./seed.sql','../seed.sql'),
   'other = """\n'+exact+'\n"""',exact.replace('["./seed.sql"]','[\n"./seed.sql",\n]')]){
  assert.equal(run(text).status,'PARTIAL');
 }
});
test('commented lookalikes are not parsed and duplicates are not trusted',()=>{
 const commented='# [db.seed]\n# enabled=true\n# sql_paths=["x.sql"]\n[db]\nnoop=true';
 assert.equal(run(commented).status,'PARTIAL');
 assert.equal(run(exact+'\nenabled = false').status,'PARTIAL');
});
test('a literal missing file is surfaced alongside unsupported patterns',()=>{
 const p=run(exact.replace('"./seed.sql"','"./seed.sql", "./*.sql"'));
 assert.equal(p.status,'STATIC_FINDINGS');
 assert.equal(p.configs[0].coverage,'PARTIAL');
 assert.equal(p.configs[0].missing.length,1);
});
