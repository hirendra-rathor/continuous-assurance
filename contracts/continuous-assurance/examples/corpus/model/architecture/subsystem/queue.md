    
                                                
   
# Queue subsystem

    
                                                      

              
                   
   
## Boundary

    
                                                             

            
              
          
   
### Scope

Admit work into the queue and make admitted work available to workers.

    
                                                                     

             
              
   
### Excludes

- Executing the work
- Persisting work across process restarts

    
                                                                
   
### Evidence

- [Fictional design assumption](corpus:demo:evidence/design)

    
                                                                            

              
                   
   
## Responsibility Allocation

    
                                                                       

             
              
          
                                  
                                
                                    
                                  
                                              
                                                                   
                                     
                                              
   
### Responsibilities

| Responsibility | Required Outcome | Selected or Required By | Source Support |
| --- | --- | --- | --- |
| Admit incoming work. | Accept work when capacity is available. | [Capacity choice](corpus:/architecture/decision/queue-capacity.md#choice) | [Fictional design assumption](corpus:demo:evidence/design) |
| Report overload. | Reject work when capacity is exhausted. | [Capacity choice](corpus:/architecture/decision/queue-capacity.md#choice) | [Fictional design assumption](corpus:demo:evidence/design) |

    
                                                                
   
### Evidence

- [Fictional design assumption](corpus:demo:evidence/design)
