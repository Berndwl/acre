import {AcreClient} from "../../sdk/typescript/src/index.ts";
const acre=new AcreClient({baseUrl:process.env.ACRE_URL||"http://127.0.0.1:8000"});
const result=await acre.runs.run({goal:"Mark order 1842 as shipped.",executionMode:"MANAGED",capabilities:["orders.get","orders.mark_shipped"],context:{capability_arguments:{"orders.get":{order_id:1842},"orders.mark_shipped":{order_id:1842}}}});console.log(result.status,result.result);
