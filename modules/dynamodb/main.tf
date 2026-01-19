resource "aws_dynamodb_table" "this" {
  name         = var.table_name
  hash_key     = var.hash_key
  range_key    = var.range_key
  billing_mode = var.billing_mode

  global_secondary_index {
    name            = "user_id_index"
    hash_key        = var.hash_key
    projection_type = "ALL"
  }

  attribute {
    name = var.hash_key
    type = "S"
  }

  attribute {
    name = var.range_key
    type = "N"
  }

  tags = merge(var.tags, {
    Name = var.table_name
  })
}
