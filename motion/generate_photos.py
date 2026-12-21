import torch,os
from diffusers import AutoPipelineForText2Image
torch.set_num_threads(4)
pipe=AutoPipelineForText2Image.from_pretrained("stabilityai/sd-turbo",torch_dtype=torch.float32);pipe.set_progress_bar_config(disable=True)
B="photorealistic music video still, 35mm film photo, sharp focus, detailed face, realistic skin, "
W="beautiful young arab woman singer, long dark hair, oversized stylish jacket, modest trendy streetwear, "
S={
'0':[B+"three young arab women singers posing together on stage, oversized jackets, sunglasses, pink and purple neon lights, smoke",
     B+W+"singing into a microphone, sunglasses, gold chain, pink neon light, close-up",
     B+"young arab woman with curly hair singing, hoop earrings, lime green jacket, purple neon background, close-up",
     B+"young blonde woman with ponytail, cyan jacket, dancing, neon purple club lights"],
'1':[B+W+"walking with suitcase on airport runway at sunset, airplane behind, wind in hair",
     B+W+"sitting in private jet cabin, sunglasses, window light, luxury",
     B+"young arab woman holding passport and boarding pass in airport terminal, smiling, golden light"],
'2':[B+W+"throwing dollar bills in the air in a luxury boutique, shopping bags, green lighting",
     B+W+"holding many shopping bags on city street, sunglasses, confident",
     B+"young arab woman with curly hair counting money, gold rings, green neon light, close-up"],
'3':[B+W+"confident pose against colorful pastel pink wall, sunglasses, fashion editorial",
     B+"young blonde woman ponytail playful pose against bright cyan wall, fashion editorial",
     B+"young arab woman with curly hair laughing against bright yellow wall, fashion editorial"],
'4':[B+W+"pointing at camera, fierce expression, industrial warehouse, yellow warning lights",
     B+"three young women walking towards camera in dark industrial tunnel, fierce, yellow lights, smoke",
     B+W+"fierce stare, hard light, dark background, close-up portrait"],
'5':[B+W+"running on city street at night, red neon lights, motion blur, energetic",
     B+"young arab woman playing drums on stage, red lights, energetic, sweat",
     B+W+"shouting into microphone, red light, dramatic, close-up"],
'6':[B+"group of young women dancing and laughing at disco party, purple lights, confetti, disco ball",
     B+W+"dancing with arms up, purple club lights, confetti, happy",
     B+"young blonde woman ponytail dancing, disco ball reflections, purple light"],
'7':[B+W+"singer on huge stadium stage seen from behind, spotlights, massive crowd",
     B+W+"singing on stage, bright spotlights, crowd hands, concert",
     B+"three young women singers performing on concert stage, orange lights, smoke"],
'8':[B+W+"on city rooftop at night, arms raised celebrating, green neon city lights",
     B+"three young women celebrating on rooftop at night, city skyline, confetti, green lights",
     B+W+"smiling at camera, sunglasses, night city bokeh, close-up"],
}
NEG="nsfw, cleavage, revealing, deformed, ugly, extra fingers"
for k,ps in S.items():
  for i,p in enumerate(ps):
    for sd in (11,):
      f=f'gen/s{k}_{i}.png'
      if os.path.exists(f):continue
      pipe(prompt=p,num_inference_steps=1,guidance_scale=0.0,width=512,height=768,generator=torch.Generator().manual_seed(sd+i*7+int(k)*31)).images[0].save(f);print(f,flush=True)
