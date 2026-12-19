"""Optional Apple GPU execution of the pinned image tower. Used only for local indexing.

Read the original ONNX weights. The prefix computes positional features once per grid.
No padded images, no missing patches. The reference for parity is the original CPU graph.
"""
from __future__ import annotations

import numpy as np

from learning import encoding

GRAPH=encoding.PATH/"onnx/vision_encoder_quantized.onnx"


def _positional(model,h,w):
    import onnx
    import onnxruntime as ort
    requested=["where_1","unsqueeze_5","unsqueeze_6"]
    needed=set(requested)
    nodes=[]
    for node in reversed(model.graph.node):
        if any(name in needed for name in node.output):
            nodes.append(node)
            needed.update(node.input)
    inputs=[v for v in model.graph.input if v.name in needed]
    outputs=[v for v in model.graph.value_info if v.name in requested]
    init=[v for v in model.graph.initializer if v.name in needed]
    graph=onnx.helper.make_graph(list(reversed(nodes)),"geometry",inputs,outputs,initializer=init)
    prefix=onnx.helper.make_model(graph,opset_imports=model.opset_import,ir_version=model.ir_version)
    onnx.external_data_helper.load_external_data_for_model(prefix,str(GRAPH.parent))
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=2
    opts.inter_op_num_threads=1
    rt=ort.InferenceSession(prefix.SerializeToString(),sess_options=opts,providers=["CPUExecutionProvider"])
    coords=np.stack(np.meshgrid(np.arange(w),np.arange(h)),axis=-1).reshape(1,h*w,2).astype(np.int64)
    return rt.run(requested,{"pixel_position_ids":coords})


class Tower:
    def __init__(self,w=45,h=24):
        import mlx.core as mx
        import onnx
        from onnx import numpy_helper,helper
        mx.set_cache_limit(32*1024*1024)
        self.w,self.h=w,h
        model=onnx.load(GRAPH,load_external_data=False)
        init={v.name:v for v in model.graph.initializer}

        def read(name):
            return numpy_helper.to_array(init[name],str(GRAPH.parent))
        self.pos,self.cos,self.sin=map(mx.array,_positional(model,h,w))
        self.index=mx.array(read("val_232").astype(np.int32))
        self.pool_gain=float(read("val_1928"))
        self.projection=mx.array(read("embed_vision.embedding_projection.weight"))
        self.norms=[]
        self.weights=[]
        for node in model.graph.node:
            attrs={a.name:helper.get_attribute_value(a) for a in node.attribute}
            if node.op_type=="MatMulNBits":
                if attrs["bits"]!=8 or attrs["block_size"]!=32:
                    raise ValueError("Incompatible quantisation")
                quant,scales,zero=(read(k) for k in node.input[1:])
                # Keep 8-bit blocks resident. Four little-endian uint8 values per
                # MLX element. Use the recorded group scales and offsets exactly.
                packed=quant.reshape(attrs["N"],attrs["K"]).view("<u4")
                self.weights.append((mx.array(packed),mx.array(scales),mx.array(-zero.astype(np.float32)*scales)))
            if node.op_type=="SimplifiedLayerNormalization":
                self.norms.append((mx.array(read(node.input[1])),attrs["epsilon"]))
        if len(self.norms)!=113 or len(self.weights)!=113:
            raise ValueError("Unexpected vision graph")
        mx.eval(self.norms,self.weights)

    def forward(self,pixels):
        import mlx.core as mx
        if pixels.shape!=(1,self.h*self.w,768):
            raise ValueError("Expected a full unpadded image grid")
        def linear(x,n):
            return mx.quantized_matmul(x,*self.weights[n],transpose=True,group_size=32,bits=8)
        def norm(x,n):
            weight,epsilon=self.norms[n]
            return mx.fast.rms_norm(x,weight,epsilon)
        def rotate(x):
            return x*self.cos+mx.take(x,self.index,axis=-1)*self.sin
        x=linear(mx.array(pixels)*2-1,0)+self.pos
        for layer in range(16):
            n=layer*7
            a=norm(x,n)
            q,k,v=(norm((linear(a,n+i)).reshape(1,-1,12,64),n+i) for i in (1,2,3))
            q,k,v=(z.transpose(0,2,1,3) for z in (rotate(q),rotate(k),v))
            attended=mx.fast.scaled_dot_product_attention(q,k,v,scale=1.)
            joined=attended.transpose(0,2,1,3).reshape(1,-1,768)
            x=x+norm(linear(joined,n+4),n+4)
            a=norm(x,n+5)
            b=linear(a,n+5)
            gelu=.5*b*(1+mx.tanh(.7978845608*(b+.044715*b*b*b)))
            x=x+norm(linear(gelu*linear(a,n+6),n+7),n+6)
        # The graph assigns patches to 3 by 3 cells and averages within each.
        pooled=x.reshape(self.h//3,3,self.w//3,3,768).mean(axis=(1,3))
        return np.asarray(norm(pooled.reshape(-1,768)*self.pool_gain,112)@self.projection.T)

    def run(self,outputs,feed):
        coords=feed["pixel_position_ids"][0]
        if not np.array_equal(coords,np.stack(np.meshgrid(np.arange(self.w),np.arange(self.h)),axis=-1).reshape(-1,2)):
            raise ValueError("The GPU indexer only supports complete row-major grids")
        return [self.forward(feed["pixel_values"])]
