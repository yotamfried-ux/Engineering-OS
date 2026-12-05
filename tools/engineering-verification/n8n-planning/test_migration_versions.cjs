'use strict';
const assert=require('node:assert/strict');
const test=require('node:test');
const {inspectMigrationVersions}=require('./migration_versions.cjs');
const s='supabase/migrations/';
test('duplicate numeric identifier preserves exact paths',()=>{
 const r=inspectMigrationVersions([s+'20260612_b.sql',s+'20260612_a.sql']);
 assert.equal(r.status,'STATIC_FINDINGS');
 assert.deepEqual(r.duplicate_versions,[{directory:s,version:'20260612',paths:[s+'20260612_a.sql',s+'20260612_b.sql']}]);
 assert.equal(r.database_execution,'NOT_TESTED');
});
test('versions are scoped separately for monorepo, no numeric coercion',()=>{
 const r=inspectMigrationVersions([s+'1_legacy.sql',s+'01_new.sql','app/'+s+'1_other.sql']);
 assert.equal(r.status,'STATIC_PASS');
 assert.equal(r.directories.length,2);
});
test('no candidates is not tested; unfamiliar name is partial',()=>{
 assert.equal(inspectMigrationVersions([]).status,'NOT_TESTED');
 assert.equal(inspectMigrationVersions([s+'old.sql']).status,'PARTIAL');
});
test('hidden generated fixtures and nested archives are not migrated as files',()=>{
 assert.equal(inspectMigrationVersions(['vendor/'+s+'1_a.sql',s+'archive/1_b.sql']).status,'NOT_TESTED');
});
test('partial filename coverage cannot hide duplicate finding',()=>{
 const r=inspectMigrationVersions([s+'1_a.sql',s+'1_b.sql',s+'malformed.sql']);
 assert.equal(r.status,'STATIC_FINDINGS');
 assert.equal(r.unrecognized_paths.length,1);
 assert.equal(r.coverage,'PARTIAL');
});
