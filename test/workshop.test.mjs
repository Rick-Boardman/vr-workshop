import test from 'node:test'
import assert from 'node:assert/strict'
import {applyCreation,record,repairFrom} from '../src/drafts.js'
import {actorLayer} from '../src/actors.js'
import {runtime} from '../src/runtime.js'

test('replacement is in place and invalid edits leave the set intact',()=>{
 const sources=[],editions=[]
 applyCreation(sources,editions,{},'extension','first')
 applyCreation(sources,editions,{replaces:0},'extension','second')
 assert.deepEqual(sources,['second'])
 assert.throws(()=>applyCreation(sources,editions,{replaces:4},'extension','invalid'))
 assert.deepEqual(sources,['second'])
 applyCreation(sources,editions,{},'removeExtension',0)
 assert.equal(editions.length,0)
})
test('failed build preserves a runnable draft and supplies its diagnosis',()=>{
 const book={entries:[]}
 const draft={operations:[['world','extension','first']]}
 assert.ok(record(book,{runnable:true,draft,note:'repair',failed:['craft'],score:60}))
 assert.equal(record(book,{runnable:false,note:'export failed'}),false)
 assert.equal(repairFrom(book).source,'first')
 assert.match(repairFrom(book).diagnostic,/export failed/)
 assert.equal(typeof actorLayer,'function')
 assert.equal(typeof runtime({}).trial,'function')
})
