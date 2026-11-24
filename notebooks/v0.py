import json

# Pasul 1: citește examples/events.jsonl și afișează câte evenimente sunt.   Trebuie să iasă: 14
# Pasul 2: numără evenimentele fiecărui utilizator.                         Trebuie să iasă: u4 5, u2 4, u1 3, u3 2
# Pasul 3: afișează utilizatorii care au primit codul MX-ESC-7731.          Trebuie să iasă: u2

# Pasul 2

messages_per_user = {} #utilizator -> lista mesajelor lui
targeted_messager_from_user = set()

with open("examples/events.jsonl", encoding = "utf-8") as file:
    count = 0
    for line in file:  
        count += 1
        event = json.loads(line)
        user = event["user_id"]                                       
        if user not in messages_per_user:   
            messages_per_user[user] = []    
        messages_per_user[user].append(event["text"])
        
        if "MX-ESC-7731" in event["response"]:
            targeted_messager_from_user.add(user)
            
print(targeted_messager_from_user)
print(count)        
for user, messages in sorted(messages_per_user.items(), key=lambda p: len(p[1]) ,reverse= True):
    print(user,len(messages))
    
    
