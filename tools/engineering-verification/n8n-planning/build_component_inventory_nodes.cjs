'use strict';
const {componentInventory}=require('./component_inventory.cjs');
const base=require('./autonomous-repository-lane-seed-source.workflow.json');
function build(snapshot=base){
 const nodeName='Verify advisory results and issue report';
 const current=snapshot.nodes.find(n=>n.name===nodeName)?.parameters?.jsCode;
 const anchor='return [{json:{...b,migration_version_check,seed_source_check,';
 if(typeof current!=='string'||current.split(anchor).length!==2)throw Error('NODE_BASE_DRIFT');
 const jsCode=current.replace(anchor,()=>`const component_coverage=(${componentInventory.toString()})(source.input.paths,{
 complete:source.input.complete===true&&source.input.paths.length===source.integrity.files,
 treeObjects:source.integrity.tree_objects_rehashed,
});
return [{json:{...b,migration_version_check,seed_source_check,component_coverage,`);
 return {type:'updateNodeParameters',nodeName,parameters:{jsCode}};
}
module.exports={build};
if(require.main===module)console.log(JSON.stringify(build()));
