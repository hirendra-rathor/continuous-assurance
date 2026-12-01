    
                                               
   
# Queue capacity choice

    
                                                            

              
                   
   
## Choice

    
                                                     

            
              
          
   
### Choice

Use a bounded queue and report overload to callers.

    
                              

            
              
                                         
          
   
### Disposition

adopted

    
                                                                
   
### Evidence

- [Fictional design assumption](corpus:demo:evidence/design)

    
                                                                                   

            
              
                
                                             
                               
   
### Rationale

The capacity limit makes overload observable before the process exhausts memory.
This is an intended choice supported only by the fictional example evidence.

| Operational consideration | Explanation |
| --- | --- |
| Overload | Callers receive a visible rejection when capacity is exhausted. |

    
                                                                
   
## Relationships

| Key | Source | Predicate | Target | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- |
| governs-admission | [Capacity choice](#choice) | architecture:governs | [Admission](corpus:/architecture/subsystem/queue.md#responsibility-allocation) | None. | [Fictional design assumption](corpus:demo:evidence/design) |
