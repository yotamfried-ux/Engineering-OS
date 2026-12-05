'use strict';

// Operator-maintained config is compiled offline into the existing inactive
// workflow. It is not webhook input and confers read-only source access only.
const repoName = /^[A-Za-z0-9][A-Za-z0-9-]{0,38}\/[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}$/;
const sha = /^[a-f0-9]{40}$/;
const exact = (object, fields) => object && typeof object === 'object' &&
  !Array.isArray(object) && Object.keys(object).length === fields.length &&
  fields.every(k => Object.hasOwn(object, k));

function buildAdmitNode(config) {
  const invalid = () => { throw Error('ADMISSION_POLICY_INVALID'); };
  if (!exact(config, ['schema_version','scope','repositories']) || config.schema_version !== 1 ||
    config.scope !== 'READ_ONLY_RESEARCH_SOURCE' || !Array.isArray(config.repositories) ||
    config.repositories.length < 1 || config.repositories.length > 100) invalid();
  const seen = new Set();
  for (const row of config.repositories) {
    if (!exact(row, ['repository','commit','tree']) ||
      typeof row.repository !== 'string' || !repoName.test(row.repository) ||
      row.repository.endsWith('.git') || typeof row.commit !== 'string' || !sha.test(row.commit) ||
      typeof row.tree !== 'string' || !sha.test(row.tree) ||
      seen.has(row.repository.toLowerCase())) invalid();
    seen.add(row.repository.toLowerCase());
  }
  return String.raw`// Generated from versioned, operator-maintained source-admission.json.
const approved = ${JSON.stringify(config.repositories)};
const body = $input.first().json.body;
if (!body || typeof body !== 'object' || Array.isArray(body) || Object.keys(body).length !== 1 ||
    !Object.hasOwn(body, 'repository') || typeof body.repository !== 'string' ||
    body.repository.length > 180) throw Error('REPOSITORY_INPUT_REQUIRED');
const repo = body.repository.replace(/^https:\/\/github\.com\//,'').replace(/\/$/,'').replace(/\.git$/,'');
const row = approved.find(x => x.repository === repo);
if (!row) throw Error('REPOSITORY_NOT_ADMITTED_FOR_READ_ONLY_RESEARCH');
return [{json:{target:{repository:row.repository,commit:row.commit,tree:row.tree},
  url:'https://api.github.com/repos/'+row.repository+'/commits/'+row.commit}}];`;
}
module.exports = { buildAdmitNode };
if (require.main === module) process.stdout.write(buildAdmitNode(require('./source-admission.json')));
