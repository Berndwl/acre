import {AcreClient} from "../../sdk/typescript/src/index.ts";
const acre=new AcreClient({baseUrl:process.env.ACRE_URL||"http://127.0.0.1:8000"});let state={"order.status":"PROCESSING"};
acre.executors.register("orders.get",async()=>({...state}));acre.executors.register("orders.mark_shipped",async()=>{state["order.status"]="SHIPPED";return{accepted:true}});
const result=await acre.runs.runWithLocalExecutors({goal:"Mark order 1842 as shipped.",capabilities:["orders.get","orders.mark_shipped"],context:{capability_arguments:{"orders.get":{order_id:1842},"orders.mark_shipped":{order_id:1842}}}});console.log(result.status);
