from caveclient import CAVEclient

client = CAVEclient("flywire_fafb_public")
print("lianjiechenggong")
print(client.info.get_datastack_info())