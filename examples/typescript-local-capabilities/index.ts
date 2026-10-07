import { AcreClient } from "../../sdk/typescript/src/index.ts";

const acre = new AcreClient({baseUrl:process.env.ACRE_URL || "http://127.0.0.1:8000"});
const calls:string[] = [];
let order = {"order.id":1842,"order.status":"PROCESSING"};

acre.local.register({
  capability:{
    id:"orders.get",
    description:"Read authoritative order state",
    sideEffect:"READ_ONLY",
    arguments:{type:"object",properties:{order_id:{type:"integer"}},required:["order_id"]}
  },
  handler:async ({order_id}:{order_id:number}) => {
    calls.push(`read:${order_id}`);
    return {...order};
  }
});

acre.local.register({
  capability:{
    id:"orders.mark_shipped",
    description:"Mark an order as shipped",
    sideEffect:"SIDE_EFFECT",
    arguments:{type:"object",properties:{order_id:{type:"integer"}},required:["order_id"]},
    expectedEffects:[{path:"order.status",equals:"SHIPPED"}],
    verificationCapability:"orders.get",
    idempotency:{supported:true}
  },
  handler:async ({order_id}:{order_id:number},context) => {
    calls.push(`write:${order_id}:${context.idempotencyKey}`);
    order={...order,"order.status":"SHIPPED"};
    return {dispatched:true};
  }
});

const result=await acre.runs.run({
  goal:"Mark order 1842 as shipped.",
  executionMode:"byo_executor",
  capabilities:["orders.get","orders.mark_shipped"],
  semanticPolicy:"NO_MODEL",
  context:{capability_arguments:{"orders.get":{order_id:1842},"orders.mark_shipped":{order_id:1842}}}
});

console.log(JSON.stringify({run_id:result.run_id,status:result.status,result:result.result,calls}));
acre.dispose();
