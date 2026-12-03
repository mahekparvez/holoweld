using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace HoloWeld
{
    /// <summary>Native Unity geometry exported from the original Three.js factory.</summary>
    public sealed class FactoryEnvironment : MonoBehaviour
    {
        [Serializable] private class Geometry { public float[] vertices, normals, uv; public int[] triangles; }
        [Serializable] private class Surface
        {
            public float[] color, repeat;
            public float metalness, roughness;
            public bool unlit;
            public string texture;
            public string[] labels;
            public int width, height;
        }
        [Serializable] private class Item
        {
            public string name;
            public int geometry, material;
            public float[] position, rotation, scale, points, color;
            public bool line;
        }
        [Serializable] private class Factory { public int version; public Geometry[] geometries; public Surface[] materials; public Item[] items; }
        private readonly List<UnityEngine.Object> owned = new List<UnityEngine.Object>();
        private static Vector3 V(float[] a) => new Vector3(a[0],a[1],a[2]);

        public void Build()
        {
            if(transform.childCount!=0)throw new InvalidOperationException("Build the factory into an empty object.");
            var resource=Resources.Load<TextAsset>("Factory/Factory");
            if(resource==null)throw new InvalidOperationException("Missing exported Factory/Factory.json.");
            var data=JsonUtility.FromJson<Factory>(resource.text);
            if(data.version!=1)throw new InvalidOperationException("Unsupported factory format.");
            var meshes=new Mesh[data.geometries.Length];
            for(int i=0;i<meshes.Length;i++){
                var g=data.geometries[i];
                var vertices=new Vector3[g.vertices.Length/3];
                var normals=new Vector3[vertices.Length];
                var uv=new Vector2[g.uv.Length/2];
                for(int j=0;j<vertices.Length;j++){
                    vertices[j]=new Vector3(g.vertices[j*3],g.vertices[j*3+1],g.vertices[j*3+2]);
                    normals[j]=new Vector3(g.normals[j*3],g.normals[j*3+1],g.normals[j*3+2]);
                }
                for(int j=0;j<uv.Length;j++)uv[j]=new Vector2(g.uv[j*2],g.uv[j*2+1]);
                // Preserve source coordinates and quaternion algebra. Unity uses clockwise
                // front faces, whereas Three.js uses counterclockwise front faces.
                var indices=(int[])g.triangles.Clone();
                for(int j=0;j<indices.Length;j+=3){int tmp=indices[j+1];indices[j+1]=indices[j+2];indices[j+2]=tmp;}
                var mesh=new Mesh{name="Factory mesh "+i,indexFormat=IndexFormat.UInt32};
                mesh.vertices=vertices;mesh.normals=normals;mesh.uv=uv;mesh.triangles=indices;mesh.RecalculateBounds();
                meshes[i]=mesh;owned.Add(mesh);
            }
            var surfaces=new Material[data.materials.Length];
            for(int i=0;i<surfaces.Length;i++){
                var s=data.materials[i];
                var template=Resources.Load<Material>(s.unlit?"HoloWeldUnlit":"HoloWeldSurface");
                if(template==null)throw new InvalidOperationException("Open the project using HOLOWELD → Open Workshop to prepare materials.");
                var mat=new Material(template){name="Factory surface "+i,color=new Color(s.color[0],s.color[1],s.color[2])};
                if(!s.unlit){mat.SetFloat("_Metallic",s.metalness);mat.SetFloat("_Glossiness",1-s.roughness);}
                if(!string.IsNullOrEmpty(s.texture)){
                    var bytes=Resources.Load<TextAsset>(s.texture);
                    if(bytes==null)throw new InvalidOperationException("Missing factory texture "+s.texture);
                    var texture=new Texture2D(s.width,s.height,TextureFormat.RGBA32,true){name=s.texture,wrapMode=TextureWrapMode.Repeat,anisoLevel=4};
                    texture.LoadRawTextureData(bytes.bytes);texture.Apply();
                    mat.mainTexture=texture;mat.mainTextureScale=new Vector2(s.repeat[0],s.repeat[1]);owned.Add(texture);
                }
                surfaces[i]=mat;owned.Add(mat);
            }
            foreach(var item in data.items){
                var obj=new GameObject(item.name);obj.transform.SetParent(transform,false);
                if(item.line){
                    var line=obj.AddComponent<LineRenderer>();line.useWorldSpace=false;line.positionCount=item.points.Length/3;
                    for(int j=0;j<line.positionCount;j++)line.SetPosition(j,new Vector3(item.points[j*3],item.points[j*3+1],item.points[j*3+2]));
                    line.startWidth=line.endWidth=.0007f;
                    var mat=new Material(Resources.Load<Material>("HoloWeldUnlit")){color=new Color(item.color[0],item.color[1],item.color[2])};
                    line.sharedMaterial=mat;owned.Add(mat);continue;
                }
                obj.transform.localPosition=V(item.position);
                var q=item.rotation;obj.transform.localRotation=new Quaternion(q[0],q[1],q[2],q[3]);
                obj.transform.localScale=V(item.scale);
                obj.AddComponent<MeshFilter>().sharedMesh=meshes[item.geometry];
                obj.AddComponent<MeshRenderer>().sharedMaterial=surfaces[item.material];
                var labels=data.materials[item.material].labels;
                if(labels!=null && labels.Length>0)AddSign(obj.transform,labels);
            }
        }

        private static void AddSign(Transform parent,string[] labels)
        {
            // The source canvas lettering becomes native editable Unity text.
            var text=new GameObject("Sign lettering").AddComponent<TextMesh>();
            text.transform.SetParent(parent,false);
            text.transform.localPosition=new Vector3(0,0,.001f);
            text.transform.localRotation=Quaternion.Euler(0,180,0);
            text.anchor=TextAnchor.MiddleCenter;text.alignment=TextAlignment.Center;
            text.fontSize=64;text.characterSize=.01f;
            text.text=string.Join("\n",labels);text.color=new Color(.89f,.92f,.94f);
            var size=text.GetComponent<MeshRenderer>().localBounds.size;
            var panel=parent.GetComponent<MeshFilter>().sharedMesh.bounds.size;
            float scale=Mathf.Min(panel.x*.88f/Mathf.Max(size.x,.001f),panel.y*.8f/Mathf.Max(size.y,.001f));
            text.transform.localScale=Vector3.one*scale;
        }

        private void OnDestroy()
        {
            // Baked assets are owned by AssetDatabase; only runtime instances are destroyed.
            if(!Application.isPlaying)return;
            foreach(var obj in owned)if(obj!=null)Destroy(obj);
        }
    }
}
