from io import BytesIO
from urllib.request import Request, urlopen

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ValidationError
from django.db import transaction
from PIL import Image, UnidentifiedImageError

from accounts.models import Category, FoodItem, MAX_FOOD_IMAGE_SIZE


DEMO_FOODS = [
    {
        "name": "Margherita Pizza",
        "description": "Stone-baked dough with tomato, fresh mozzarella, basil and olive oil.",
        "category": "Pizza",
        "price": "12.50",
        "image": "photo-1571407970349-bc81e7e96d47",
    },
    {
        "name": "Pepperoni Pizza",
        "description": "A crisp, golden crust topped with mozzarella and savoury pepperoni.",
        "category": "Pizza",
        "price": "14.00",
        "image": "photo-1513104890138-7c749659a591",
    },
    {
        "name": "Chicken Burger",
        "description": "Grilled chicken, garden lettuce and house sauce in a toasted bun.",
        "category": "Burger",
        "price": "11.50",
        "image": "photo-1568901346375-23c9450c58cd",
    },
    {
        "name": "Garden Veggie Burger",
        "description": "A hearty vegetable patty with tomato, greens and creamy herb dressing.",
        "category": "Burger",
        "price": "10.00",
        "image": "photo-1550547660-d9450f859349",
    },
    {
        "name": "Crispy French Fries",
        "description": "Hand-cut potatoes fried until crisp and finished with sea salt.",
        "category": "Fast Food",
        "price": "5.00",
        "image": "photo-1573080496219-bb080dd4f877",
    },
    {
        "name": "Grilled Chicken Sandwich",
        "description": "Toasted artisan bread layered with grilled chicken and fresh greens.",
        "category": "Fast Food",
        "price": "9.50",
        "image": "photo-1528735602780-2552fd46c7af",
    },
    {
        "name": "Creamy Chicken Pasta",
        "description": "Tender chicken and pasta tossed in a silky parmesan cream sauce.",
        "category": "Fast Food",
        "price": "13.50",
        "image": "photo-1473093295043-cdd812d0e601",
    },
    {
        "name": "Golden Fried Chicken",
        "description": "Juicy chicken pieces in a crunchy, seasoned golden coating.",
        "category": "Fast Food",
        "price": "12.00",
        "image": "photo-1626082927389-6cd097cdc6ec",
    },
    {
        "name": "Chicken Biryani",
        "description": "Fragrant basmati rice layered with spiced chicken and warm aromatics.",
        "category": "Rice and Meals",
        "price": "15.00",
        "image": "photo-1633945274405-b6c8069047b0",
    },
    {
        "name": "Homestyle Chicken Curry",
        "description": "Slow-simmered chicken in a gently spiced, comforting curry sauce.",
        "category": "Rice and Meals",
        "price": "14.50",
        "image": "photo-1567188040759-fb8a883dc6d8",
    },
    {
        "name": "Vegetable Fried Rice",
        "description": "Wok-tossed rice with seasonal vegetables, scallions and sesame.",
        "category": "Rice and Meals",
        "price": "10.50",
        "image": "photo-1603133872878-684f208fb84b",
    },
    {
        "name": "Fresh Orange Juice",
        "description": "Freshly squeezed oranges served chilled.",
        "category": "Drinks",
        "price": "4.50",
        "image": "photo-1600271886742-f049cd451bba",
    },
    {
        "name": "Classic Cold Coffee",
        "description": "Slow-brewed coffee blended with milk and served over ice.",
        "category": "Drinks",
        "price": "5.50",
        "image": "photo-1461023058943-07fcbe16d735",
    },
    {
        "name": "Chocolate Fudge Cake",
        "description": "Rich chocolate sponge finished with a smooth fudge frosting.",
        "category": "Desserts",
        "price": "7.00",
        "image": "photo-1578985545062-69928b1d9587",
    },
    {
        "name": "Vanilla Bean Ice Cream",
        "description": "Creamy vanilla bean ice cream served with a delicate crisp wafer.",
        "category": "Desserts",
        "price": "6.00",
        "image": "photo-1501446529957-6226bd447c46",
    },
]


class Command(BaseCommand):
    help = "Create optional demo menu items with verified Unsplash food photographs."

    def handle(self, *args, **options):
        category_names = {item["category"] for item in DEMO_FOODS}
        categories = {
            name.casefold(): Category.objects.filter(name__iexact=name).first()
            for name in category_names
        }
        missing = sorted(
            name for name in category_names
            if categories[name.casefold()] is None
        )
        if missing:
            raise CommandError(
                "Create these categories before seeding demo food: "
                + ", ".join(missing)
            )

        created_count = 0
        skipped_count = 0
        for item in DEMO_FOODS:
            if FoodItem.objects.filter(name__iexact=item["name"]).exists():
                skipped_count += 1
                continue
            image_content, image_extension = self.download_image(item["image"])
            food = FoodItem(
                name=item["name"],
                description=item["description"],
                category=categories[item["category"].casefold()],
                price=item["price"],
                is_available=True,
            )
            try:
                with transaction.atomic():
                    food.image.save(
                        f'{item["image"]}.{image_extension}',
                        ContentFile(image_content),
                        save=False,
                    )
                    food.full_clean()
                    food.save()
            except ValidationError as exc:
                raise CommandError(
                    f'Could not create demo item "{item["name"]}": {exc}'
                ) from exc
            created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Demo food seed finished: {created_count} created, "
                f"{skipped_count} existing sample names skipped."
            )
        )
        self.stdout.write(
            "Demo photographs: Unsplash CDN (https://unsplash.com/license)."
        )

    def download_image(self, photo_id):
        url = (
            f"https://images.unsplash.com/{photo_id}"
            "?w=720&h=480&fit=crop&auto=format&q=80"
        )
        request = Request(
            url,
            headers={
                "Accept": "image/jpeg",
                "User-Agent": "GatherAndGrainDemo/1.0",
            },
        )
        try:
            with urlopen(request, timeout=30) as response:
                content = response.read(MAX_FOOD_IMAGE_SIZE + 1)
        except OSError as exc:
            raise CommandError(f"Could not download demo image {photo_id}.") from exc

        if len(content) > MAX_FOOD_IMAGE_SIZE:
            raise CommandError(f"Demo image {photo_id} exceeds the 5 MB limit.")
        try:
            with Image.open(BytesIO(content)) as image:
                image_format = image.format
                image.verify()
        except (UnidentifiedImageError, OSError) as exc:
            raise CommandError(f"Demo image {photo_id} is not a valid image.") from exc
        extension = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}.get(image_format)
        if not extension:
            raise CommandError(f"Demo image {photo_id} uses an unsupported format.")
        return content, extension
