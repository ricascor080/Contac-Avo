"""
Quita los modelos de ejemplo que no forman parte del proceso del cliente
(recepciones/corridas por calibre, embarques, liquidaciones, compras/CFDI,
tipo de cambio) y la opinión 32-D del productor.
Las tablas se borran en orden de dependencia (compatible con SQLite y PostgreSQL).
"""
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("operacion", "0002_productor_activo_productor_telefono_and_more"),
    ]

    operations = [
        migrations.DeleteModel(name="CorridaCalibre"),
        migrations.DeleteModel(name="Corrida"),
        migrations.DeleteModel(name="Liquidacion"),
        migrations.DeleteModel(name="Recepcion"),
        migrations.DeleteModel(name="Embarque"),
        migrations.DeleteModel(name="Compra"),
        migrations.DeleteModel(name="TipoCambio"),
        migrations.RemoveField(model_name="productor", name="opinion_32d"),
    ]
