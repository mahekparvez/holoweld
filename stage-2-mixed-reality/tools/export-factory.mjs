// Execute the original factory builders, without a browser or WebGL renderer.
import {readFile, writeFile, mkdir} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {dirname, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createServer} from '../../stage-1-simulation/node_modules/vite/dist/node/index.js';
import * as T from '../../stage-1-simulation/node_modules/three/build/three.module.js';

const stage=resolve(dirname(fileURLToPath(import.meta.url)),'../../stage-1-simulation');
const output=resolve(stage,'../stage-2-mixed-reality/Unity/Assets/Resources/Factory');
await mkdir(output,{recursive:true});
// Only the procedural textures and sign canvas are needed. No DOM rendering.
globalThis.document={createElement(tag){
  if(tag!=='canvas')throw new Error(`Unexpected DOM dependency: ${tag}`);
  const canvas={width:0,height:0,labels:[],pixels:null};
  const context={
    createImageData(w,h){return {data:new Uint8ClampedArray(w*h*4)};},
    putImageData(image){canvas.pixels=image.data;},
    fillRect(){},
    fillText(text){canvas.labels.push(text);},
  };
  canvas.getContext=()=>context;
  return canvas;
}};
const server=await createServer({root:stage,configFile:false,optimizeDeps:{noDiscovery:true,include:[]},server:{middlewareMode:true,ws:false},appType:'custom'});
try{
  const {Station}=await server.ssrLoadModule('/src/scene.ts');
  const obstacles=[];
  const station={room:new T.Group(),rig:new T.Group(),clamps:[],
    cableAnchor:new T.Vector3(.83,.56,-.22),robot:{setObstacle(box){obstacles.push({min:box.min.toArray(),max:box.max.toArray()});}}};
  Station.prototype.buildRoom.call(station);
  Station.prototype.buildBench.call(station);
  const geometries=[],materials=[],items=[];
  const geometryIds=new Map(),materialIds=new Map();
  let textureCount=0;
  const pending=[];
  for(const [label,root] of [['Room',station.room],['Bench',station.rig]]){
    root.updateMatrixWorld(true);
    root.traverse(obj=>{
      if(!obj.isMesh && !obj.isLine)return;
      const g=obj.geometry,m=obj.material;
      // Seam guide is a line; it is exported as an explicit polyline.
      if(obj.isLine){items.push({name:'Seam guide',line:true,points:Array.from(g.attributes.position.array),color:m.color.toArray()});return;}
      let geometry=geometryIds.get(g);
      if(geometry===undefined){
        geometry=geometries.length;geometryIds.set(g,geometry);
        geometries.push({vertices:Array.from(g.attributes.position.array),normals:Array.from(g.attributes.normal.array),
          uv:g.attributes.uv?Array.from(g.attributes.uv.array):[],
          triangles:g.index?Array.from(g.index.array):Array.from({length:g.attributes.position.count},(_,i)=>i)});
      }
      let material=materialIds.get(m);
      if(material===undefined){
        material=materials.length;materialIds.set(m,material);
        const entry={color:m.map?.image?.labels?.length?[.13,.16,.18]:m.color.toArray(),metalness:m.metalness??0,roughness:m.roughness??1,unlit:!!m.isMeshBasicMaterial,
          texture:'',repeat:[1,1],labels:[]};
        if(m.map){
          const image=m.map.image;
          entry.labels=image.labels??[];
          if(image.pixels){
            entry.texture=`Factory/Texture${textureCount++}`;
            entry.width=image.width;entry.height=image.height;entry.repeat=m.map.repeat.toArray();
            pending.push(writeFile(resolve(output,entry.texture.split('/')[1]+'.bytes'),image.pixels));
          }
        }
        materials.push(entry);
      }
      const pos=new T.Vector3(),rot=new T.Quaternion(),scale=new T.Vector3();
      obj.matrixWorld.decompose(pos,rot,scale);
      items.push({name:`${label} ${items.length+1}`,geometry,material,position:pos.toArray(),rotation:rot.toArray(),scale:scale.toArray()});
    });
  }
  const source=await readFile(resolve(stage,'src/scene.ts'));
  const data={version:1,source:'stage-1-simulation/src/scene.ts',sourceSha256:createHash('sha256').update(source).digest('hex'),
    geometries,materials,items,obstacles};
  await Promise.all(pending);
  await writeFile(resolve(output,'Factory.json'),JSON.stringify(data)+'\n');
  console.log(`Exported original factory: ${items.length} render objects, ${geometries.length} meshes, ${textureCount} textures, ${obstacles.length} obstacle bounds.`);
}finally{await server.close();delete globalThis.document;}
